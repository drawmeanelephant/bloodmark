# Clean host gate

Run `./host-checks/run.sh` from any directory. It exports the tracked tree at
`643ac976799cb9a1086f6725368b762c82aa4ac6` from `~/dev/boris-blood`, fetches
its locked dependencies, and runs check, test, lint, and the `boris.main` build
with Blood 0.0.21. Set `BORIS_BLOOD_REPO` or `BLOOD` to override those paths.
The export, home, dependencies and binary are temporary and removed on exit;
the checkout and its local edits are not used. Git, tar, network access to the
locked dependencies, and the Blood toolchain are required. All four commands
run even if one fails, and the gate exits nonzero if any fail. Fetch or setup
failure stops the gate.

[results.txt](results.txt) records the run on 2026-12-26, including all lint
advisories. This is a host build/test gate, not a Zig parity check.

## Legacy comparison

Run `python3 oracle/run.py` for the Milestone 0 oracle gate described in [the
oracle notes](../oracle/README.md). It runs the pinned parity self-comparison
twice in independent clean temporary exports, requires the normalized results
to match, checks a real-process stdout mutation, and invokes
`check_mutations.py` for the comparator mutation categories.

Run `python3 host-checks/check_mutations.py` alone to verify the pinned Blood
comparator against changed file bytes, a missing path, an extra path, a changed
exit status, and reversed stderr diagnostic order. These are synthetic calls to
the pinned `compare_results` implementation, not mutated executables. The
script verifies the comparator digest before loading it and prints each
isolated detection.

Run `python3 host-checks/parity.py` to export and build both hosts from the
pins in [the oracle runner](../oracle/run.py), then execute the existing
`--m2` profile in isolated sites. This requires Zig 0.17.1, Blood 0.0.21,
Python with tarfile data filters, Git and access to the pinned dependencies.
`BORIS_ZIG_REPO` defaults to `~/dev/boris`. The Blood overrides above apply
here too. This profile excludes the default HTML build and the intentional
spike mismatch. It does not exercise new Blood Mark input.

On 2026-12-31, macOS 27.4 arm64, Python 3.14.11, Zig 0.17.1 and Blood 0.0.21:

- `python3 host-checks/check_mutations.py` exited 0, reporting `changed bytes`
  (`tree: bytes differ: x`), `missing path` (`tree: missing in candidate: x`),
  `extra path` (`tree: extra in candidate: y`), `exit status`
  (`exit: oracle=1 candidate=0`), and `diagnostic order`
  (`stderr line 1: oracle='first' candidate='second'`).
- `BLOOD=$HOME/.blood/toolchains/v0.0.21/blood python3 host-checks/parity.py`
  exited 0 and passed 432/432 comparisons: 80 validation runs, 64 IR runs and
  288 check runs. It fetched the two locked Blood dependencies
  (`pkg: 2 verified dependencies`), so this gate required network access to
  those dependencies. The run used the same pinned Zig revision
  `b19bccc3b3acb8be20692d6c7c32750affc982be` and Blood repository revision
  `643ac976799cb9a1086f6725368b762c82aa4ac6`.
- The run also verified the two clean-directory identity runs and mutation
  categories through `oracle/run.py`; exact observed oracle evidence is
  recorded in [the oracle notes](../oracle/README.md).

[parity-results.txt](parity-results.txt) records the earlier 2026-12-26
`--m2` output with the same 432/432 count. As described in
[the oracle notes](../oracle/README.md), the pinned runner compares decoded
lines for stdout and stderr. It cannot certify arbitrary binary stream
equivalence, and the comparator mutation checks are unit-level rather than
real-process mutations except for the stdout wrapper check in `oracle/run.py`.
