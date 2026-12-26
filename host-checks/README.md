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

Run `python3 host-checks/check_mutations.py` to verify the pinned Blood
repository comparator against missing and extra paths, changed file bytes,
reversed stderr diagnostics and a changed exit status. These are synthetic
comparisons against the pinned code. The script verifies the comparator
digest before loading it.

Run `python3 host-checks/parity.py` to export and build both hosts from the
pins in [the oracle runner](../oracle/run.py), then execute the existing
`--m2` profile in isolated sites. This requires Zig 0.17.1, Blood 0.0.21,
Python with tarfile data filters, Git and access to the pinned dependencies.
`BORIS_ZIG_REPO` defaults to `~/dev/boris`. The Blood overrides above apply
here too. This profile excludes the default HTML build and the intentional
spike mismatch. It does not exercise new Blood Mark input.

On 2026-12-26, macOS arm64, the pinned [legacy comparison](parity-results.txt) passed 432/432 comparisons, including 80 validation runs, 64 IR runs and 288 check runs. The five supplemental comparator mutations were detected. As described in [the oracle notes](../oracle/README.md), the pinned runner compares decoded lines for stdout and stderr. It cannot certify arbitrary binary stream equivalence.
