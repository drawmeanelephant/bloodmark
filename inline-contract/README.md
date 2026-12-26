# Candidate InlineMarkdown fixtures

These fixtures record the proposed `InlineMarkdown` boundary from
`SPEC.md` section 4. Accepted cases include expected inline IR and the inline
HTML bytes that fit inside a structured paragraph. Rejections record the
expected reason. Exact diagnostic codes and offsets remain open.

Run `python3 inline-contract/run.py` for the offline consistency check. To
exercise a candidate implementation, pass its executable with
`python3 inline-contract/run.py --binary /path/to/markpage`. The runner writes a
temporary `Document` with each string as `InlineMarkdown` inside a
`Paragraph`, calls `host-checks/structured_adapter.py`, and compares returned
`body.json` and `html.html` with the fixture expectations.
Rejection cases require a single diagnostic
within the inline record, exit status 1 and no artifacts. The runner checks
accepted cases first so a binary that rejects every InlineMarkdown record fails.

The offline checks establish fixture consistency only. The structured inspector
at `cc1cc62` does not yet implement InlineMarkdown.
