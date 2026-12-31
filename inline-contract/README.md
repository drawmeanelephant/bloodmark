# Candidate InlineMarkdown fixtures

These fixtures record the proposed `InlineMarkdown` boundary from
`SPEC.md` section 4. Accepted cases include expected inline IR and the inline
HTML bytes that fit inside a structured paragraph. Rejections pin candidate
exact diagnostic codes, messages, decoded Markdown ranges, and original `.bmark`
byte ranges. These expectations are submitted for independent review; offline
consistency does not freeze them as an acceptance contract.

Run `python3 inline-contract/run.py` for the offline consistency check and
`python3 -m unittest inline-contract/test_run.py` for source-map mutations and
end-to-end fake-candidate checks. To exercise a candidate implementation, pass
its executable with `python3 inline-contract/run.py --binary /path/to/markpage`.
The runner writes a temporary `Document` with each string as `InlineMarkdown`
inside a `Paragraph`, calls `host-checks/structured_adapter.py`, and compares
returned `body.json` and `html.html` with the fixture expectations.

Rejection cases require exit status 1, no artifacts or publication, and one
compact diagnostic on stderr with a final LF. Fields, field order, code, message,
path, and exact original byte span must all match the fixture. The offline check
derives the original span from the decoded range using the IR contract's rule
that each decoded byte maps to its entire original scalar or escape. Accepted
cases run first so a binary that rejects every InlineMarkdown record fails.

The offline checks establish fixture and source-map consistency only. They do
not invoke a host compiler or establish implementation conformance. Block-level
`Markdown`/`Commonmark`, formatted Footnote content, and the pinned corpus runs
remain separate issue #1 work.
