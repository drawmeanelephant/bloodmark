# Legacy Zig oracle gate

Run `python3 oracle/run.py` with Python 3.12+, Git, and Zig 0.17.1 on PATH. By default the Git object stores are `~/dev/boris` and `~/dev/boris-blood`; use `--zig-repo PATH` and `--runner-repo PATH` to select other local clones containing the pinned commits. All source exports, build products, caches, and test sites are temporary and are removed on exit. Neither checkout is modified: sources are exported with `git archive` into clean temporary directories, and each run has its own source trees and local build cache.

## Pins

- Zig Boris oracle revision: `b19bccc3b3acb8be20692d6c7c32750affc982be` (`boris/2026.12.3`), exported from the Zig repository.
- Legacy parity harness and probe revision: Boris Blood `643ac976799cb9a1086f6725368b762c82aa4ac6`, including `scripts/parity.py` with SHA-256 `92befb452f083cb8358d8db40cd5764750e1a983589ce2550ef9e161e170fa6a`, verified before execution.
- Toolchain: Zig `0.17.1` and Python 3.12+ (observed with Python 3.14.11).

Before building, each clean temporary Zig global cache is seeded with any package archives in `$ZIG_GLOBAL_CACHE_DIR/p`, or `~/.cache/zig/p` when that variable is unset. If those archives are present, the build needs no dependency fetch or network access; if they are absent, Zig may fetch the pinned dependencies. The package cache is copied into each run's temporary directory, while the compiled build cache remains local to that exported source tree.

## Gate contract

`python3 oracle/run.py` performs these steps and exits nonzero on any failure:

1. Verifies the Zig version and the pinned parity runner SHA-256.
2. Performs two independent clean-directory identity runs (`run1` and `run2`). Each run exports both pinned revisions into a fresh temporary directory, builds the Zig oracle from that clean export with an independent cache, prints the compiler version and binary SHA-256, and runs the pinned `scripts/parity.py --self-test`. The gate fails if either run exits nonzero or if the two runs' normalized self-test output lines differ. At this pin the self-test reports `83/83 passed` and `self-test: PASS`, producing 87 normalized result lines.
3. Runs a real-process stdout mutation: a wrapper executes the actual compiler and then appends `MUTATED-OUTPUT\n` to stdout. The gate requires the pinned runner to report `FAIL fixtures-valid validate`, a `stdout line` difference, exit status 1, and `--- 0/1 passed`.
4. Runs `host-checks/check_mutations.py` against the pinned comparator, which proves isolated detection of changed bytes, a missing path, an extra path, a changed exit status, and reversed diagnostic order.
5. If `--candidate /absolute/path/to/executable` is supplied, runs the full legacy comparison against that candidate and exits nonzero on any difference.

`python3 host-checks/check_mutations.py` can also be run alone; it verifies the pinned comparator digest, checks identity, and prints each of the five isolated mutation detections. `host-checks/README.md` describes the separate host build/test and `--m2` parity gates.

## Evidence

On 2026-12-31, macOS 27.4 arm64, Python 3.14.11, and Zig 0.17.1, with network access blocked through an unroutable proxy to exercise the seeded package cache, `python3 oracle/run.py` exited 0 and reported:

- `run1 binary sha256: 7010657b43110686c995a4c280a62d0f7aaaa11c5fbcb47d2d79fc06b28d5912`
- `run2 binary sha256: 771f35f5c5fe1ce54af0e9c195e72b09a977aa3466dcb22258e93f11f63a06fc`
- both runs: `83/83 passed` and `self-test: PASS`
- `Clean-directory identity: two independent runs matched (87 normalized lines)`
- real compiler stdout mutation detected: `FAIL fixtures-valid validate`, `stdout line 1: oracle='<missing>' candidate='MUTATED-OUTPUT'`, `--- 0/1 passed`
- comparator mutations detected: `changed bytes` (`tree: bytes differ: x`), `missing path` (`tree: missing in candidate: x`), `extra path` (`tree: extra in candidate: y`), `exit status` (`exit: oracle=1 candidate=0`), and `diagnostic order` (`stderr line 1: oracle='first' candidate='second'`)

No dependency fetch occurred in that run because the cached package archives were present. The two clean builds produced different binary hashes, consistent with the upstream note that clean-build hashes differ; this records evidence of these builds, not a reproducible binary pin.

This is a legacy compatibility gate, not Blood Mark conformance. It does not establish cross-platform reproducibility, independent fixture correctness, a complete release toolchain pin, or candidate parity unless a candidate is supplied. The identity gate normalizes temporary root paths and compares the pinned self-test's decoded result lines, not full output-tree inventories or binary bytes. The real-process mutation exercises stdout detection only; the other mutation categories are unit checks against the pinned comparator's `compare_results`, not mutated executables. The inherited harness decodes streams with replacement and compares lines, so byte differences in invalid UTF-8 or final-newline handling alone can escape stream comparison. Empty directories and file metadata are not included in its tree snapshots. Its corpus and commands are inherited as pinned, including the spike probe, and are not independently reviewed here.
