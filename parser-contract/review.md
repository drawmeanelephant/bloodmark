# Independent fixture audit

Reviewed the syntax contract and every fixture expectation by tracing source bytes, token boundaries, grammar decisions, and tree spans. This is an independent hand audit; it is not parser conformance evidence. Existing expectations were preserved.

## Existing 28 fixtures

- `bare-dollar.json`, `nul-string.json`, `invalid-escape.json`, `unterminated-string.json`: lexical rejection and byte spans match the forbidden scalar / escape / EOF rules.
- `binary-bom.json`, `binary-invalid-utf8.json`: BOM and first-invalid-byte diagnostics match the pre-lexing rules.
- `crlf-valid.json`, `lone-cr.json`: CRLF is accepted as whitespace; lone CR is rejected at its byte.
- `double-comma.json`, `missing-close.json`, `negative-number.json`, `executable-call.json`, `root-mismatch.json`: unexpected token or EOF spans match left-to-right grammar parsing; unsupported punctuation is lexical failure.
- `empty-page.json`, `empty-fragment.json`, `empty-string.json`, `duplicate-fields-syntax.json`, `nested-values.json`: roots, field order, duplicate preservation, and node spans match the syntax-only tree contract.
- `escaped-string.json`, `utf8-string.json`: decoded values and per-output-byte source mappings match (including both UTF-8 bytes mapping to the complete scalar span).
- `integer-max.json`, `integer-overflow.json`, `leading-zero.json`: integer boundary and malformed leading-zero token behavior match.
- `file-size-maximum.json`, `file-size-overflow.json`: the concatenated byte counts are exactly 8,388,608 and 8,388,609; the final comment is legal at EOF, and oversize rejection takes precedence.
- `string-size-overflow.json`: decoded value length is 1,048,577 bytes and the limit diagnostic covers the complete string token.
- `nesting-maximum.json`, `nesting-overflow.json`: root record is container 1; the cases contain 127 and 128 nested arrays respectively, so the 128th and 129th total containers are accepted and rejected as specified.

No correction to an existing expectation is proposed.

## Added boundaries

- `string-size-maximum.json`: exact 1,048,576-byte decoded string succeeds, with full value and byte map.
- `all-escapes.json`: each permitted escape succeeds; each produced byte maps to its complete escape.
- `utf8-continuation.json`, `utf8-truncated.json`, `utf8-overlong.json`, `utf8-surrogate.json`: representative invalid UTF-8 classes report the first invalid byte.

`string-size-maximum.json` stores its million repeated `a` bytes and consecutive one-byte source mappings with repeat and linear-map projections. Expanding both descriptors was checked against the prior full expectation for exact JSON equality before replacing it; the expected tree is unchanged.

## Integrity verifier

The verifier now checks parent containment and source order for nodes and fields, field extents, and monotonic source-map ordering while allowing repeated source spans for multibyte scalars or multi-byte escapes. It still cannot establish grammar correctness or prove diagnostics and mappings against the source; that remains the purpose of this review and a future parser conformance runner.

Run from the workspace root with `python3 parser-contract/verify_fixtures.py`.
