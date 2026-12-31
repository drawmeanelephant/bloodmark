# Differential host comparison

`compare_hosts.py` runs two candidate adapters on the same frozen input snapshot and compares their complete result trees. It complements independently reviewed golden fixtures; it does not replace them, establish language conformance, or run legacy parity. No paired Zig/Blood Mark result is recorded here because a Zig Blood Mark adapter is not currently present.

## Adapter boundary

Each adapter receives the established arguments:

```text
ADAPTER [ADAPTER-ARGS...] --content-root ABSOLUTE_DIR --output-dir ABSOLUTE_DIR --publication-dir ABSOLUTE_DIR
```

The runner first copies the input into a private master snapshot. It then runs the Blood and Zig adapters sequentially at the same absolute content, artifact, publication, and working-directory paths, recreating those paths from the master before each run. This avoids false differences from embedded temporary paths and from source edits during the first run. Stdout must be empty. Exit statuses other than 0 and 1, timeouts, launch failures, symlinks, and non-regular output entries are harness errors.

The actual output contains `blood/` and `zig/` directories with `status.json`, raw `stdout` and `stderr`, and preserved artifact/publication trees. Complete relative path inventories and bytes are compared, including empty directories and failure streams. Review these raw trees before sharing them because an adapter can include local paths in its own output.

## Run

Choose a fresh actual-output path and supply shell-quoted adapter commands plus metadata files:

```sh
python3 host-checks/compare_hosts.py \
  --content-root /path/to/input \
  --actual /tmp/bloodmark-differential \
  --blood-adapter '/path/to/blood-adapter --option' \
  --zig-adapter '/path/to/zig-adapter --option' \
  --blood-metadata /tmp/blood.json \
  --zig-metadata /tmp/zig.json
```

The actual path must not exist or overlap the input. Each metadata file has exactly these fields:

```json
{
  "repository": "https://github.com/drawmeanelephant/boris-blood",
  "revision": "0123456789abcdef0123456789abcdef01234567",
  "toolchain": "Blood 0.0.28",
  "adapter_revision": "0123456789abcdef0123456789abcdef01234567",
  "dirty": false,
  "adapter_dirty": false
}
```

Replace the example values with the exact host repository, full 40-character host and Bloodmark adapter revisions, and actual toolchain version. Repository URLs must be credential-free HTTPS URLs. Set `dirty` or `adapter_dirty` to `true` when the corresponding working tree contains uncommitted changes; a commit SHA alone does not identify those bytes. The runner adds the Bloodmark adapter repository URL itself.

The command exits 0 only for `match`, 1 for `different` or `error`, and 2 for setup or metadata errors. `provenance.json` uses the IR canonical JSON encoding and records:

- the format `bloodmark-differential/1` and result;
- `legacy_parity: "not-evaluated"` in every report;
- sorted input directories and per-file SHA-256 hashes;
- both metadata records and any sanitized harness errors.

It contains no timestamp, local checkout path, or adapter command line. A `match` means only that both adapters produced identical trees for this input snapshot. Diagnostic validity, semantic conformance, reviewed expected bytes, toolchain provenance beyond the supplied metadata, and legacy compatibility still require their separate gates.

## Harness tests

```sh
python3 -m unittest host-checks/test_compare_hosts.py
```

The fake-adapter tests cover frozen inputs, identical absolute paths, matching failure streams, different outputs, process errors, timeouts, unsafe trees, metadata and output-path rejection before invocation, dirty flags, and the CLI entry point. They establish harness behavior only, not compiler conformance.
