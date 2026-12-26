"""Exercise the isolated page inspector against reviewed artifacts and source changes."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
IR = ROOT / "ir-contract"
sys.path.insert(0, str(IR))
from check_semantics import verify_bytes
from check_relations import validate_graph, validate_endnotes


def main(binary):
    adapter = [sys.executable, "-B", HERE / "structured_adapter.py", binary.resolve()]
    with tempfile.TemporaryDirectory() as folder:
        tmp = Path(folder)
        subprocess.run([sys.executable, "-B", ROOT / "acceptance/run.py",
                        "--actual", tmp / "results", "--", *adapter], check=True)

        def inspect(content, name, expected_error=None):
            output = tmp / name
            result = subprocess.run([*adapter, "--content-root", content, "--output-dir", output,
                                     "--publication-dir", tmp / "site"], capture_output=True)
            if result.stdout or (tmp / "site").exists():
                raise AssertionError("unexpected stdout or publication")
            if expected_error:
                if result.returncode != 1 or output.exists() or json.loads(result.stderr)[0]["code"] != expected_error:
                    raise AssertionError(result)
                return
            if result.returncode or result.stderr:
                raise AssertionError(result)
            data = {file.name: file.read_bytes() for file in output.iterdir()}
            verify_bytes(data["body.json"], data["provenance.json"])
            validate_graph(json.loads(data["dependencies.json"]), json.loads(data["sources.json"]))
            validate_endnotes(json.loads(data["body.json"]))
            return data

        for case, inputs, names in (
            ("roundtrip", "inputs", ("body.json", "dependencies.json", "sources.json", "provenance.json")),
            ("pony", ".", ("body.json", "body.html")),
        ):
            data = inspect(IR / case / inputs, case)
            for name in names:
                if data["html.html" if name == "body.html" else name] != (IR / case / name).read_bytes():
                    raise AssertionError(f"{case}/{name} differs from reviewed bytes")

        content = tmp / "content"
        content.mkdir()
        page = content / "source.bmark"
        source = (IR / "pony/source.bmark").read_text()
        page.write_text(source.replace("Pony {}", 'Footnote { id: "early", text: "Early" }')
                        .replace('Note { id: "aside" }', 'Note { id: "aside" }, Note { id: "early" }, Note { id: "aside" }'))
        body = json.loads(inspect(content, "order")["body.json"])
        if [(n["id"], n["occurrences"]) for n in body["endnotes"]] != [("aside", 2), ("early", 1)]:
            raise AssertionError("endnotes must follow first reference order")
        page.write_text(source.replace('Note { id: "aside"', 'Note { id: "missing"'))
        inspect(content, "missing", "ENOTE")
        page.write_text(source.replace("level: 1", "level: 2"))
        inspect(content, "level", "EHEADING")

        page.write_text(source.replace("Pony {}", 'Markdown { text: "Unsupported" }'))
        inspect(content, "unsupported", "ETYPE")
        page.write_text(source.replace("After", "<em>&"))
        if b"<p>&lt;em&gt;&amp;" not in inspect(content, "escape")["html.html"]:
            raise AssertionError("literal text must be escaped")
        page.write_text(source)
        (content / "legacy.md").touch()
        inspect(content, "mixed", "EPATH")
        (content / "legacy.md").unlink()
        includes = content / "includes"
        includes.mkdir()
        fragment = includes / "detail.bmark"
        fragment.write_text('const FRAGMENT: Fragment = Fragment { needs: [], body: [Include { path: "includes/a.bmark" }] }')
        inspect(content, "undeclared", "ENEED")
        fragment.write_bytes((IR / "roundtrip/inputs/includes/detail.bmark").read_bytes())
        directive = 'Include { path: "includes/detail.bmark" }'
        page.write_text((IR / "roundtrip/inputs/pages/roundtrip.bmark").read_text()
                        .replace(directive, f"{directive}, {directive}"))
        repeated = inspect(content, "repeated")
        edges = json.loads(repeated["dependencies.json"])["edges"]
        if len(edges) != 2 or edges[0]["at"] == edges[1]["at"]:
            raise AssertionError("repeated includes need distinct sites")
        origins = {entry["pointer"]: entry["origins"]
                   for entry in json.loads(repeated["provenance.json"])["entries"]}
        for index, edge in enumerate(edges, 1):
            if origins[f"/blocks/{index}"][0]["include_chain"] != [edge["at"]]:
                raise AssertionError("include chain differs from the dependency site")
        for output in (content, tmp / "site", tmp / "repeated"):
            result = subprocess.run([*adapter, "--content-root", content, "--output-dir", output,
                                     "--publication-dir", tmp / "site"], capture_output=True)
            if result.returncode != 2 or (tmp / "site").exists():
                raise AssertionError("unsafe artifact directory accepted")
    print("Structured inspection checks passed")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
