#!/usr/bin/env python3
"""Run an acceptance adapter against each starter fixture in isolated roots."""
from __future__ import annotations

import argparse
import json
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

import compare
import recovery_failure_verify
import recovery_scenarios
import recovery_tree
import recovery_verify

ROOT = Path(__file__).resolve().parent
SUCCESS = "01-success"
FAILURE = "02-heading-title-mismatch"


TIMEOUT_SECONDS = 10


def safe_tree(path: Path) -> bool:
    """Accept only real directories and regular files, never follow symlinks."""
    try:
        mode = path.lstat().st_mode
        if stat.S_ISREG(mode):
            return True
        if not stat.S_ISDIR(mode):
            return False
        return all(safe_tree(entry) for entry in path.iterdir())
    except OSError:
        return False


def same_tree(left: Path, right: Path) -> bool:
    if not safe_tree(left) or not safe_tree(right) or not left.is_dir() or not right.is_dir():
        return False
    def contents(root: Path) -> dict[str, bytes | None]:
        return {p.relative_to(root).as_posix(): p.read_bytes() if p.is_file() else None
                for p in root.rglob("*")}
    return contents(left) == contents(right)


def run_adapter(command: list[str], actual: Path, root: Path = ROOT, timeout: float = TIMEOUT_SECONDS) -> list[str]:
    errors = compare.verify_manifest(root)
    if errors:
        return errors
    # Never overwrite an existing path, including a dangling symlink, or write into fixtures.
    if actual.exists() or actual.is_symlink():
        return [f"actual output path already exists: {actual}"]
    resolved = actual.resolve()
    fixture_root = (root / "cases").resolve()
    if resolved == fixture_root or fixture_root in resolved.parents or resolved in fixture_root.parents:
        return [f"actual output overlaps fixture data: {actual}"]
    try:
        actual.mkdir(parents=True, exist_ok=False)
    except OSError as exc:
        return [f"could not create actual output directory: {exc}"]
    for case_id in (SUCCESS, FAILURE):
        fixture = root / "cases" / case_id
        out = actual / case_id
        out.mkdir()
        with tempfile.TemporaryDirectory(prefix=f"bloodmark-{case_id}-") as temp:
            work = Path(temp)
            content = work / "content"
            pages = content / "pages"
            pages.mkdir(parents=True)
            shutil.copyfile(fixture / "source.bmark", pages / "hello.bmark")
            publication = work / "publication"
            if case_id == FAILURE:
                shutil.copytree(fixture / "prior-tree", publication)
            artifacts = work / "artifacts"
            artifacts.mkdir()
            try:
                proc = subprocess.run(
                    [*command, "--content-root", str(content), "--output-dir", str(artifacts),
                     "--publication-dir", str(publication)],
                    cwd=work, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                    check=False, timeout=timeout,
                )
            except (OSError, subprocess.TimeoutExpired) as exc:
                errors.append(f"{case_id}: adapter failed to run: {exc}")
                continue
            expected_code = 0 if case_id == SUCCESS else 1
            if proc.returncode != expected_code:
                errors.append(f"{case_id}: adapter exited {proc.returncode}, expected {expected_code}")
            if proc.stdout:
                errors.append(f"{case_id}: unexpected stdout")
            if case_id == SUCCESS and proc.stderr:
                errors.append(f"{case_id}: unexpected stderr")
            if not safe_tree(artifacts) or not artifacts.is_dir():
                errors.append(f"{case_id}: artifact tree contains a symlink or non-regular entry")
            else:
                for entry in artifacts.iterdir():
                    if entry.name in ("status.json", "diagnostics.json", "prior-tree"):
                        errors.append(f"{case_id}: reserved artifact name: {entry.name}")
                        continue
                    dest = out / entry.name
                    if entry.is_dir():
                        shutil.copytree(entry, dest)
                    else:
                        shutil.copyfile(entry, dest)
            status = {"exit_code": proc.returncode}
            if case_id == FAILURE:
                preserved = same_tree(publication, fixture / "prior-tree")
                status["published_tree"] = "absent" if preserved else "present"
                if not preserved:
                    errors.append(f"{case_id}: prior publication tree changed or is unsafe")
                if publication.exists() or publication.is_symlink():
                    if safe_tree(publication) and publication.is_dir():
                        shutil.copytree(publication, out / "prior-tree")
                    else:
                        errors.append(f"{case_id}: unsafe prior publication tree")
                (out / "diagnostics.json").write_bytes(proc.stderr)
            elif publication.exists() or publication.is_symlink():
                if not safe_tree(publication):
                    errors.append(f"{case_id}: unsafe publication tree")
            (out / "status.json").write_text(json.dumps(status, separators=(",", ":")) + "\n")
    return errors


def recovery_logical_outcome(exit_code: int | None, stderr: bytes) -> str:
    if exit_code == 0:
        return "success"
    if exit_code == 1:
        return "content-failure"
    if exit_code == 2:
        try:
            record = json.loads(stderr)
            kind = record["kind"]
        except (ValueError, KeyError, TypeError):
            return "unclassified"
        if kind in ("host-error", "recovery-error", "lock-contention"):
            return kind
    return "unclassified"


def run_recovery(command: list[str], actual: Path, root: Path = ROOT,
                 timeout: float = TIMEOUT_SECONDS) -> list[str]:
    errors = compare.verify_manifest(root)
    if errors:
        return errors
    try:
        scenarios = recovery_scenarios.load_scenarios(root)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        return [f"invalid recovery fixtures: {exc}"]
    if not command:
        return ["recovery adapter command must be nonempty"]
    if actual.exists() or actual.is_symlink():
        return [f"actual output path already exists: {actual}"]
    resolved = actual.resolve()
    fixture_roots = [(root / "cases").resolve(), (root / "recovery").resolve()]
    if any(resolved == fixture or fixture in resolved.parents or resolved in fixture.parents
           for fixture in fixture_roots):
        return [f"actual output overlaps fixture data: {actual}"]
    try:
        actual.mkdir(parents=True, exist_ok=False)
    except OSError as exc:
        return [f"could not create actual output directory: {exc}"]
    for scenario in scenarios:
        scenario_id = scenario["id"]
        with tempfile.TemporaryDirectory(prefix=f"bloodmark-recovery-{scenario_id}-") as temp:
            work = Path(temp)
            output = work / "output"
            output.mkdir()
            publication = output / "site"
            stage = output / ".site.bloodmark-stage"
            backup = output / ".site.bloodmark-backup"
            for key, path in (("O", publication), ("S", stage), ("B", backup)):
                recovery_tree.materialize(scenario["initial"][key], path)
            content = work / "content"
            artifacts = work / "artifacts"
            recovery_tree.materialize(
                scenario.get("initial_content", recovery_tree.empty_directory()), content
            )
            recovery_tree.materialize(
                scenario.get("initial_artifacts", recovery_tree.empty_directory()), artifacts
            )
            for step_index, step in enumerate(scenario["steps"]):
                invocation = step["invocation"]
                invocation_id = invocation["id"]
                trace = work / f"trace-{step_index}-{invocation_id}.json"
                try:
                    proc = subprocess.run(
                        [*command, *invocation["adapter_args"],
                         "--content-root", str(content), "--output-dir", str(artifacts),
                         "--publication-dir", str(publication),
                         "--recovery-mode", invocation["mode"],
                         "--scenario-id", scenario_id,
                         "--invocation-id", invocation_id,
                         "--fault-point", invocation["fault_point"],
                         "--trace-file", str(trace)],
                        cwd=work, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                        check=False, timeout=timeout,
                    )
                    exit_code = proc.returncode
                    stdout = proc.stdout
                    stderr = proc.stderr
                except subprocess.TimeoutExpired as exc:
                    exit_code = None
                    stdout = exc.stdout or b""
                    stderr = exc.stderr or b""
                    errors.append(f"{scenario_id}/{invocation_id}: adapter timed out")
                except OSError as exc:
                    exit_code = None
                    stdout = b""
                    stderr = b""
                    errors.append(f"{scenario_id}/{invocation_id}: adapter failed to run: {exc}")
                if exit_code not in (None, 0, 1, 2):
                    errors.append(f"{scenario_id}/{invocation_id}: unexpected adapter exit {exit_code}")
                try:
                    trace_mode = trace.lstat().st_mode
                    trace_raw = trace.read_bytes() if stat.S_ISREG(trace_mode) else None
                except OSError:
                    trace_raw = None
                if trace_raw is None:
                    errors.append(f"{scenario_id}/{invocation_id}: missing or unsafe trace file")
                record = {
                    "artifacts": recovery_tree.capture(artifacts),
                    "content": recovery_tree.capture(content),
                    "invocation_id": invocation_id,
                    "logical_outcome": recovery_logical_outcome(exit_code, stderr),
                    "raw_exit_code": exit_code,
                    "scenario_id": scenario_id,
                    "stderr_hex": stderr.hex(),
                    "stdout_hex": stdout.hex(),
                    "trace_hex": trace_raw.hex() if trace_raw is not None else None,
                    "trees": {
                        "O": recovery_tree.capture(publication),
                        "S": recovery_tree.capture(stage),
                        "B": recovery_tree.capture(backup),
                    },
                }
                path = compare.recovery_invocation_path(actual, scenario, step_index, invocation)
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(recovery_verify.canonical_bytes(record))
    return errors


def recovery_self_test() -> None:
    with tempfile.TemporaryDirectory() as temp:
        base = Path(temp)
        adapter = base / "reference_recovery.py"
        adapter.write_text('''import argparse, json, os, pathlib, shutil, stat, sys, time
p=argparse.ArgumentParser()
p.add_argument("--content-root", required=True)
p.add_argument("--output-dir", required=True)
p.add_argument("--publication-dir", required=True)
p.add_argument("--recovery-mode", required=True)
p.add_argument("--scenario-id", required=True)
p.add_argument("--invocation-id", required=True)
p.add_argument("--fault-point", required=True)
p.add_argument("--trace-file", required=True)
p.add_argument("--fixture-stage", choices=["O1"])
p.add_argument("--fixture-partial-stage", choices=["s"])
p.add_argument("--mutate", default="")
a=p.parse_args()
O=pathlib.Path(a.publication_dir)
S=O.parent/("."+O.name+".bloodmark-stage")
B=O.parent/("."+O.name+".bloodmark-backup")
content=pathlib.Path(a.content_root)
artifacts=pathlib.Path(a.output_dir)
trace_path=pathlib.Path(a.trace_file)
events=[]
def write_trace():
 trace_path.write_text(json.dumps(events,sort_keys=True,separators=(",",":"))+"\\n")
def emit(event,operation):
 events.append({"sequence":len(events),"event":event,"operation":operation})
 write_trace()
def present(path):
 try:
  path.lstat(); return True
 except FileNotFoundError:
  return False
def operation(name,action):
 emit("operation-attempt",name); action(); emit("operation-complete",name)
def write_new_stage():
 S.mkdir()
 (S/"empty-new").mkdir()
 (S/"nested").mkdir()
 (S/"nested"/"new.bin").write_bytes(bytes.fromhex("fe00ff"))
 (S/"new.txt").write_bytes(b"new output\\n")
def write_partial_stage():
 S.mkdir()
 (S/"nested").mkdir()
 if a.mutate=="partial":
  new_bin=bytes.fromhex("fe00ff"); new_text=b"new output\\n"
 else:
  new_bin=bytes.fromhex("fe00"); new_text=b"new out"
 (S/"nested"/"new.bin").write_bytes(new_bin)
 (S/"new.txt").write_bytes(new_text)
def host_failure(name):
 record={"kind":"host-error","operation":name,"message":"host operation failed: "+name}
 return json.dumps(record,separators=(",",":")).encode()+b"\\n"
operation("lock-acquire",lambda:None)
emit("operation-attempt","path-preflight")
invalid=None
for path in (O,S,B):
 if present(path) and not stat.S_ISDIR(path.lstat().st_mode):
  invalid="path-preflight"; break
if invalid is None:
 emit("operation-complete","path-preflight")
code=0
kind=None
failure=None
stderr_bytes=b""
if invalid is not None:
 code=2; kind="recovery-error"; failure=invalid
elif not present(B):
 if present(S): operation("stage-cleanup",lambda:shutil.rmtree(S))
elif not present(O):
 operation("restore-backup",lambda:os.rename(B,O))
 if present(S): operation("stage-cleanup",lambda:shutil.rmtree(S))
elif not present(S):
 operation("backup-cleanup",lambda:shutil.rmtree(B))
else:
 emit("operation-attempt","unexpected-state")
 code=2; kind="recovery-error"; failure="unexpected-state"
if code==0:
 emit("recovery-complete",None)
 if a.recovery_mode=="build":
  if a.fixture_stage!="O1":
   raise ValueError("build requires --fixture-stage O1")
  emit("build-started",None)
  fault=a.fault_point
  if a.mutate=="fault":
   fault="none"
  if fault=="validation":
   operation("stage-cleanup",lambda:None)
   stderr_bytes=b'[{"code":"EHEADING","path":"pages/hello.bmark","start":137,"end":144,"message":"first heading text must equal the document title"}]\\n'
   code=1
  elif fault=="render":
   emit("operation-attempt","render")
   operation("stage-cleanup",lambda:None)
   stderr_bytes=host_failure("render")
   code=2
  elif fault=="stage-write":
   operation("render",lambda:None)
   emit("operation-attempt","stage-write")
   operation("stage-cleanup",lambda:None)
   stderr_bytes=host_failure("stage-write")
   code=2
  elif fault=="stage-write-cleanup":
   if a.fixture_partial_stage!="s":
    raise ValueError("stage-write-cleanup requires --fixture-partial-stage s")
   operation("render",lambda:None)
   emit("operation-attempt","stage-write")
   write_partial_stage()
   emit("operation-attempt","stage-cleanup")
   stderr_bytes=host_failure("stage-cleanup")
   code=2
  elif fault=="none":
   if a.fixture_partial_stage is not None:
    raise ValueError("partial stage selector requires stage-write-cleanup")
   operation("render",lambda:None)
   operation("stage-write",write_new_stage)
   if present(O):
    operation("backup-rename",lambda:os.rename(O,B))
   operation("install-rename",lambda:os.rename(S,O))
   if present(B):
    operation("backup-cleanup",lambda:shutil.rmtree(B))
  else:
   raise ValueError("unknown fault point: "+fault)
if not stderr_bytes and code==2:
 record={"kind":kind,"operation":failure,"message":"recovery operation failed: "+failure}
 stderr_bytes=json.dumps(record,separators=(",",":")).encode()+b"\\n"
if a.mutate=="tree":
 if present(O) and O.is_dir():
  (O/"mutant").write_bytes(b"mutant")
 else:
  O.mkdir(); (O/"mutant").write_bytes(b"mutant")
elif a.mutate=="stdout":
 print("noise")
elif a.mutate=="trace":
 emit("build-started",None)
elif a.mutate=="build":
 emit("build-started",None); (artifacts/"noise").write_bytes(b"noise")
elif a.mutate=="content":
 (content/"mutant").write_bytes(b"mutant")
elif a.mutate=="stderr":
 stderr_bytes=b"{}\\n"
elif a.mutate=="symlink":
 target=O.parent/"target"
 if present(O): os.rename(O,target)
 else: target.mkdir()
 os.symlink(target,O)
elif a.mutate=="missing-trace":
 trace_path.unlink()
elif a.mutate=="timeout":
 time.sleep(2)
elif a.mutate=="exit":
 sys.exit(0 if code==2 else 2)
if stderr_bytes:
 sys.stderr.buffer.write(stderr_bytes)
sys.exit(code)
''', encoding="utf-8")
        command = [sys.executable, str(adapter)]
        actual = base / "actual"
        errors = run_recovery(command, actual)
        assert not errors, errors
        assert not compare.compare_recovery(actual), compare.compare_recovery(actual)
        assert len(list(actual.rglob("invocation.json"))) == len(recovery_scenarios.EXPECTED_IDS)
        cli_actual = base / "cli-actual"
        proc = subprocess.run(
            [sys.executable, str(ROOT / "run.py"), "--recovery-actual", str(cli_actual), "--", *command],
            capture_output=True, timeout=60, check=False,
        )
        assert proc.returncode == 0, proc.stderr.decode(errors="replace")
        compared = subprocess.run(
            [sys.executable, str(ROOT / "compare.py"), "--recovery-actual", str(cli_actual)],
            capture_output=True, timeout=60, check=False,
        )
        assert compared.returncode == 0, compared.stderr.decode(errors="replace")
        mutations = {
            "tree": "trees differs",
            "stdout": "stdout_hex differs",
            "trace": "trace_hex differs",
            "build": "artifacts differs",
            "content": "content differs",
            "exit": "raw_exit_code differs",
            "stderr": "stderr_hex differs",
            "symlink": "trees differs",
        }
        for mode, expected in mutations.items():
            mutated = base / f"actual-{mode}"
            errors = run_recovery([*command, "--mutate", mode], mutated)
            assert not errors, (mode, errors)
            comparison = compare.compare_recovery(mutated)
            assert any(expected in error for error in comparison), (mode, comparison)
            for scenario_id in recovery_scenarios.EXPECTED_IDS:
                assert any(error.startswith(scenario_id + ":") and expected in error
                           for error in comparison), (mode, scenario_id, comparison)
        failure_ids = recovery_failure_verify.EXPECTED_IDS
        for mode, expected in (("fault", "trees differs"), ("fault", "logical_outcome differs"),
                               ("partial", "trees differs")):
            mutated = base / f"actual-{mode}-{expected}"
            errors = run_recovery([*command, "--mutate", mode], mutated)
            assert not errors, (mode, errors)
            comparison = compare.compare_recovery(mutated)
            targets = failure_ids if mode == "fault" else ("build-05-first-partial-stage",)
            for scenario_id in targets:
                assert any(error.startswith(scenario_id + ":") and expected in error
                           for error in comparison), (mode, expected, scenario_id, comparison)
        for mode, expected in (("missing-trace", "trace file"), ("timeout", "timed out")):
            errors = run_recovery([*command, "--mutate", mode], base / f"actual-{mode}",
                                  timeout=0.2 if mode == "timeout" else 10)
            assert any(expected in error for error in errors), (mode, errors)
        marker = base / "started"
        marker_adapter = base / "marker.py"
        marker_adapter.write_text(f"from pathlib import Path; Path({str(marker)!r}).touch()")
        existing = base / "existing"
        existing.mkdir()
        assert run_recovery([sys.executable, str(marker_adapter)], existing)
        assert not marker.exists()
        for fixture_name in ("scenarios.json", "build-scenarios.json", "failure-scenarios.json"):
            fixture_copy = base / f"fixture-copy-{fixture_name}"
            shutil.copytree(ROOT / "cases", fixture_copy / "cases")
            shutil.copytree(ROOT / "recovery", fixture_copy / "recovery")
            shutil.copyfile(ROOT / "manifest.json", fixture_copy / "manifest.json")
            target = fixture_copy / "recovery" / fixture_name
            target.write_bytes(target.read_bytes() + b" ")
            invalid_actual = base / f"invalid-{fixture_name}"
            assert run_recovery([sys.executable, str(marker_adapter)], invalid_actual, fixture_copy)
            assert not marker.exists() and not invalid_actual.exists()
    print("recovery subprocess runner self-tests passed")


def self_test() -> None:
    # Fake processes only exercise the harness; fixture bytes remain the expected oracle.
    with tempfile.TemporaryDirectory() as temp:
        base = Path(temp)
        adapter = base / "fake_adapter.py"
        adapter.write_text(f'''import argparse, pathlib, shutil, sys
p=argparse.ArgumentParser()
p.add_argument("--content-root"); p.add_argument("--output-dir"); p.add_argument("--publication-dir")
a=p.parse_args(); content=pathlib.Path(a.content_root); out=pathlib.Path(a.output_dir)
case="02-heading-title-mismatch" if "Other" in (content/"pages/hello.bmark").read_text() else "01-success"
fixtures=pathlib.Path({str(ROOT)!r})/"cases"/case
if case.startswith("01"):
 for n in ("body.json","dependencies.json","sources.json","provenance.json","html.html"): shutil.copyfile(fixtures/n,out/n)
 sys.exit(0)
sys.stderr.buffer.write((fixtures/"diagnostics.json").read_bytes()); sys.exit(1)
''')
        actual = base / "actual"
        assert not run_adapter([sys.executable, str(adapter)], actual)
        assert not compare.compare(actual), compare.compare(actual)
        assert run_adapter([sys.executable, str(adapter)], actual)
        assert not compare.compare(actual), compare.compare(actual)
        malicious = base / "malicious.py"
        malicious.write_text('''import argparse, pathlib, sys, time
p=argparse.ArgumentParser(); p.add_argument("mode"); p.add_argument("--content-root"); p.add_argument("--output-dir"); p.add_argument("--publication-dir")
a=p.parse_args(); out=pathlib.Path(a.output_dir); pub=pathlib.Path(a.publication_dir)
if a.mode == "stdout": print("noise")
if a.mode == "stderr": print("noise", file=sys.stderr)
if a.mode in ("status.json", "diagnostics.json"): (out/a.mode).write_text("forged")
if a.mode == "artifact-link": (out/"link").symlink_to(pathlib.Path(a.content_root)/"pages/hello.bmark")
if a.mode == "prior-link" and pub.exists():
 (pub/"sentinel.txt").unlink(); (pub/"sentinel.txt").symlink_to(pathlib.Path(a.content_root)/"pages/hello.bmark")
if a.mode == "timeout": time.sleep(2)
sys.exit(1 if pub.exists() else 0)
''')
        for mode in ("stdout", "stderr", "status.json", "diagnostics.json", "artifact-link", "prior-link", "timeout"):
            errors = run_adapter([sys.executable, str(malicious), mode], base / ("actual-" + mode), timeout=0.2 if mode == "timeout" else 10)
            expected = {"stdout": "unexpected stdout", "stderr": "unexpected stderr", "status.json": "reserved artifact", "diagnostics.json": "reserved artifact", "artifact-link": "symlink", "prior-link": "prior publication", "timeout": "timed out"}[mode]
            assert any(expected in error for error in errors), (mode, errors)
        fixture_copy = base / "fixture-copy"
        shutil.copytree(ROOT / "cases", fixture_copy / "cases")
        shutil.copytree(ROOT / "recovery", fixture_copy / "recovery")
        shutil.copyfile(ROOT / "manifest.json", fixture_copy / "manifest.json")
        (fixture_copy / "cases" / SUCCESS / "source.bmark").write_text("changed")
        marker = base / "started"
        marker_adapter = base / "marker.py"
        marker_adapter.write_text(f"from pathlib import Path; Path({str(marker)!r}).touch()")
        assert run_adapter([sys.executable, str(marker_adapter)], base / "invalid", fixture_copy)
        assert not marker.exists() and not (base / "invalid").exists()
        assert run_adapter([sys.executable, str(adapter)], ROOT / "cases" / "new")
        (actual / FAILURE / "prior-tree/sentinel.txt").write_bytes(b"mutated")
        assert any("bytes differ" in item for item in compare.compare(actual))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true")
    outputs = parser.add_mutually_exclusive_group()
    outputs.add_argument("--actual", type=Path, help="starter output directory to create")
    outputs.add_argument("--recovery-actual", type=Path, help="recovery output directory to create")
    parser.add_argument("adapter", nargs=argparse.REMAINDER, help="adapter command, after --")
    args = parser.parse_args()
    if args.self_test:
        self_test()
        recovery_self_test()
        print("acceptance subprocess runner self-tests passed")
        return 0
    command = args.adapter[1:] if args.adapter and args.adapter[0] == "--" else args.adapter
    if args.recovery_actual is not None:
        if not command:
            parser.error("provide --recovery-actual DIR and an adapter command after --")
        errors = run_recovery(command, args.recovery_actual)
        if not errors:
            errors = compare.compare_recovery(args.recovery_actual)
        if errors:
            print("recovery acceptance run failed:")
            for error in errors:
                print(f"- {error}")
            return 1
        print("recovery acceptance run passed")
        return 0
    if args.actual is None or not command:
        parser.error("provide --actual DIR and an adapter command after --")
    errors = run_adapter(command, args.actual)
    if not errors:
        errors = compare.compare(args.actual)
    if errors:
        print("acceptance run failed:")
        for error in errors:
            print(f"- {error}")
        return 1
    print("acceptance run passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
