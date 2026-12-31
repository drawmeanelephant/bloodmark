# InlineMarkdown fixtures

These fixtures pin the `InlineMarkdown` boundary from
`SPEC.md` section 4. Accepted cases include expected inline IR and the inline
HTML bytes that fit inside a structured paragraph. Rejections pin exact
diagnostic codes, messages, decoded Markdown ranges, and original `.bmark`
byte ranges. The fixture expectations and their source maps are the contract
baseline for this gate; offline consistency establishes fixture and harness
agreement, not implementation conformance.

Run `python3 inline-contract/run.py` for the offline consistency check and
`python3 -m unittest inline-contract/test_run.py` for source-map mutations and
end-to-end fake-implementation checks. To exercise an implementation, pass
its executable with `python3 inline-contract/run.py --binary /path/to/markpage`.
The runner writes a temporary `Document` with each string as `InlineMarkdown`
inside a `Paragraph` and calls `host-checks/structured_adapter.py`. Accepted
cases require exactly `body.json`, `provenance.json`, `dependencies.json`,
`sources.json`, and `html.html`. They compare the complete body, including root
metadata, heading, paragraph, and empty endnotes, with the fixture-derived
expectation. The runner also checks canonical JSON, semantic body/provenance
coverage, endnote and graph relationships, the exact single-page dependency
graph and empty source registry for this input, and exact HTML bytes. Fake
implementation tests mutate each of those boundaries as well as missing and extra
artifacts.

Rejection cases require exit status 1, no artifacts or publication, and one
compact diagnostic on stderr with a final LF. Fields, field order, code, message,
path, and exact original byte span must all match the fixture. The offline check
derives the original span from the decoded range using the IR contract's rule
that each decoded byte maps to its entire original scalar or escape. Accepted
cases run first so a binary that rejects every InlineMarkdown record fails.

The offline and fake-implementation checks establish fixture, source-map, and
artifact-validation consistency only. They do not invoke a host compiler or
establish native implementation conformance. Enabling this gate in
the default real-host gate remains separate until native InlineMarkdown support
lands. Block-level `Markdown`/`Commonmark`, formatted Footnote content, and the
pinned corpus runs remain separate [issue #1](https://github.com/drawmeanelephant/bloodmark/issues/1)
work.
