# Pinned Markdown corpora

This directory freezes the upstream examples required by `SPEC.md` §4 and
§8. The bytes are checked in so corpus verification does not need network
access or a Markdown implementation.

Run `python3 upstream/tools/verify.py` from the repository root to check the
offline corpus. The verifier checks pinned SHA-256 digests, parses the checked-in
upstream `spec.txt` files using the upstream example-block convention, and
compares the reproduced JSON bytes with the checked-in fixtures. It also checks
the expected example counts and section names.

## Running an implementation

`python3 upstream/tools/run.py --commonmark-command ARG [ARG ...]` runs all 652
CommonMark examples. The command is started once per example, receives the
Markdown bytes on stdin, and must write only the rendered HTML bytes to stdout.
Each stdout is compared byte for byte with the fixture, including final
newlines. A nonzero exit, an unstartable command, or any output difference is a
failure. The runner reports totals and exits nonzero if any example fails.

For GFM, pass a separate command with `--gfm-command ARG [ARG ...]`; if omitted,
the CommonMark command is used for GFM too. GFM commands receive the same stdin
and stdout contract. Put a literal `{extensions}` argv item in the GFM command
where extension names should be inserted; the runner replaces it with that
example's enabled extension names as individual argv items. If the preceding
argv item is `--extension`, it expands to repeated `--extension NAME` pairs;
this leaves the option out for disabled examples. The `disabled`
metadata marker is never passed as an extension name, though its example is
still run. For example, an adapter
that accepts repeated `--extension NAME` options can be run as:

```sh
python3 upstream/tools/run.py \
  --commonmark-command ./build/markdown-cli \
  --gfm-command ./build/markdown-cli --gfm --extension '{extensions}'
```

If the extension placeholder is omitted, the GFM command receives no
per-example extension names, so it must configure the needed extensions itself.
All 23 selected GFM examples are run, including both examples marked disabled
in the upstream task-list section. There are no skipped cases. The offline
corpus verifier runs first; if verification fails, neither implementation
command is started.

Run the runner self-tests with `python3 -m unittest upstream/tools/test_run.py`.

## Contents

- `commonmark/0.31.2/spec.txt` and `spec.json`: the full CommonMark 0.31.2
  specification source and its 652 example fixtures.
- `gfm/0.29-gfm/spec.txt`: the pinned GFM specification source.
- `gfm/0.29-gfm/4.10-tables.json`, `5.3-task-list-items.json`,
  `6.5-strikethrough.json`, and `6.9-autolinks.json`: every example from the
  four GFM sections named in `SPEC.md`.
- `SOURCES.json`: revision, source URL, license, counts, and SHA-256 digests.
- `LICENSE-CC-BY-SA-4.0.txt`: attribution and license notice for the
  specification text and extracted examples.

The GFM task-list section's two examples are marked `"disabled": true`,
matching their `example disabled` markers in upstream `spec.txt`. The upstream
GFM test runner excludes those examples; they remain present here because the
contract calls for all examples from the section. No parser behavior is
asserted by this corpus verification.
