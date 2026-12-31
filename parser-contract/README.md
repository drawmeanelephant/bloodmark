# Parser milestone contract

This is a deliberately narrow, independently testable **syntax-only** milestone. It produces a generic syntax tree for a single declarative Blood-shaped source file. It does not validate document fields, parse Markdown, resolve graph edges, publish output, or execute Blood. It is a syntactic subset; no claim is made that documents type-check as Blood. Document/Fragment schema names are implicit. SPEC.md section 2 incorporates this grammar and literal escaping by reference as normative. The native Blood implementation runs against this fixture set through the [isolated build](../host-checks/IMPLEMENTATION.md).

## Input and lexical rules

Input is bytes. First reject size greater than 8,388,608 bytes, then reject a leading UTF-8 BOM, then reject malformed UTF-8; then tokenize the entire file from left to right before parsing. A lexing error wins over any parsing error even if the parse error would occur earlier. No Unicode normalization. All positions below are byte offsets, zero based and half open; EOF errors use `[length,length]`. CRLF is a newline, LF is a newline, lone CR is an error. Outside strings whitespace is ASCII space, tab, LF, CRLF, or `//` followed by bytes up to but excluding a line ending. Comments at EOF are allowed. No other comment syntax exists.

Tokens: identifiers `[A-Za-z_][A-Za-z0-9_]*`; unsigned decimal integer `0` or `[1-9][0-9]*`, at most 4294967295 (larger digit-only tokens produce `ELIMIT` spanning the token); punctuation `: = { } [ ] ,`; and string literals described below. Exact identifiers `const`, `true`, `false` are reserved. Decimal digits immediately followed by a letter, underscore or another digit after an initial zero are a single invalid token (`ELEX`, span of entire contiguous alphanumeric/underscore run). Unknown characters produce `ELEX` spanning their UTF-8 scalar. Tokenize the longest identifier. A string starts and ends with `"`, permits literal UTF-8 scalars except NUL, `$`, `"`, `\\`, CR and LF, and accepts only `\\`, `\"`, `\n`, `\r`, `\t`, and `\u{24}` escapes. Invalid escape or forbidden scalar produces `ELEX` covering the escape or scalar; unterminated string reports `ELEX` from its opening quote through EOF. Decoded string size is at most 1,048,576 UTF-8 bytes; exceedance is `ELIMIT` covering the whole string token. NUL is forbidden even through an escape; no other Unicode escapes are legal.

Lexed tokens do not include whitespace or comments. A malformed UTF-8 error covers one byte at the start of the first ill-formed sequence. For example, both a truncated E2 82 and E2 28 A1 report [0,1). A stray continuation after a valid scalar points at the stray byte. This matches the surrogate and truncated fixtures, even when the decoder discovers the error on a later byte or at EOF. A BOM error spans `[0,3]`. An oversize-file error spans `[0,length]` and takes priority over all other errors. Decode string escapes before constructing the syntax tree. Each decoded byte carries an original-source mapping: each byte of a literal scalar maps to the full source byte span of that scalar; bytes produced by an escape map to the entire escape. A zero-length position before the next scalar maps to its source start; EOF of decoded string maps to the start of the closing quote. A nonempty decoded range maps from its first mapped start through its last mapped end.

## Grammar

```ebnf
file = "const" ( "DOCUMENT" ":" "Document" "=" document
               | "FRAGMENT" ":" "Fragment" "=" fragment ) EOF ;
document = "Document" record_body ;
fragment = "Fragment" record_body ;
record = identifier record_body ;
record_body = "{" [ field { "," field } [ "," ] ] "}" ;
field = identifier ":" value ;
value = string | integer | "true" | "false" | array | record ;
array = "[" [ value { "," value } [ "," ] ] "]" ;
```

`identifier` excludes reserved words. Exactly one declaration is permitted. Syntax errors report `ESYNTAX` on the unexpected token, or the EOF position if missing. Parse left to right and stop at the first error; do not recover or emit a partial tree. Both root declaration name and record type must match the grammar. A trailing comma is allowed only once. This grammar is deliberately broader than the eventual closed semantic schema: `Unknown {}` and duplicate fields parse successfully here and MUST be rejected by the later schema-validation milestone, not silently accepted as valid publication. Arrays are untyped here. Disallow nesting deeper than 128 value containers, counting the root record as 1; report `ELIMIT` on the opening token of container 129. A record's opening token for this purpose is its identifier, an array's is `[`. Bounds are checked before descending.

## Output shape for this milestone

The parser API returns either one diagnostic `{code,start,end}` or a tree. Diagnostic codes are exactly `EUTF8`, `ELEX`, `ESYNTAX`, `ELIMIT`. No message bytes or CLI interface are prescribed here. The test-only JSON projection has root `{root, value}` where root is `DOCUMENT` or `FRAGMENT`; the value uses these shapes:

* record: `{"kind":"record","name":string,"span":[start,end],"fields":[...]}`. Record span starts at its name and ends after `}`. Each field is `{"name":string,"name_span":[start,end],"value":node}`. Field order and duplicates are preserved.
* array: `{"kind":"array","span":[start,end],"items":[...]}` including brackets.
* string: `{"kind":"string","span":[start,end],"value":string,"map":[[start,end],...]}` including quotes; the map has one entry per decoded UTF-8 byte.
* integer: `{"kind":"integer","span":[start,end],"value":integer}`.
* boolean: `{"kind":"boolean","span":[start,end],"value":boolean}`.

Output object key order is not part of this parser API; fixture runner compares JSON values, array order and numbers exactly. The eventual canonical byte format is a separate milestone. The API must not expose a document as valid or publish it merely because this syntax parse succeeded.

## Fixtures and running

Each `cases/*.json` contains `source` (a JSON string whose UTF-8 bytes are the complete input) and `expect`, a tree or one diagnostic. Binary fixtures instead use hex bytes in `source_hex`. Large cases may use `source_parts`, an array of strings and objects `{ "text": STRING, "count": UINT }`; concatenate literal strings and the UTF-8 bytes of `text` repeated `count` times. Exactly one of these three source forms is present. The maximum string fixture uses a narrowly scoped projection inside its string node: `{ "repeat": { "text": STRING, "count": UINT } }` expands the decoded value, and `{ "linear_map": { "start": UINT, "stride": UINT, "width": UINT, "count": UINT } }` expands source spans to `[start + i*stride, start + i*stride + width]` for each `i` in `[0,count)`. These descriptors are fixture storage only; a runner expands them before comparing the parser's ordinary JSON projection. The verifier accepts them only in the string value and map positions. These expectations are hand-authored from the grammar, not generated by an implementation. A runner must construct the source bytes according to its source form, call the parser once, compare the complete expanded JSON projection to `expect`, and fail on missing or extra keys or cases. Read every `.json` case in byte-sorted filename order. The files are hash-pinned in the frozen contract baseline; independent expectation review remains required before they gate Milestone 2. The runner requires a separately built parser. The review below covers the current boundary cases.

## Integrity check and review status

From the workspace root run:

```sh
python3 parser-contract/verify_fixtures.py
```

The verifier checks the manifest's SHA-256 digest and complete JSON-case inventory, fixture shape, source-span bounds, record and field spelling, primitive spans and expanded string-map bounds. It does **not** parse the input according to the grammar or prove that an expected diagnostic, source map or tree is correct. The manifest is an integrity baseline, not evidence of independent review. Review the expectations against this contract, including generated large-input boundaries, before using this corpus as a release gate. Changes to fixture bytes or the manifest require separate contract review.

The 34-fixture suite covers integer maximum and overflow, container nesting maximum and overflow, BOM, several malformed UTF-8 classes, CRLF, lone CR, leading zero, forbidden dollar and NUL, invalid and supported escapes, unterminated strings, executable punctuation, missing delimiters, duplicate commas and fields, UTF-8 spans and decoded escape mapping, and exact file and decoded-string size boundaries. [review.md](review.md) records an independent fixture audit of those expectations; it is a fixture audit, not grammar proof or parser conformance evidence. The verifier remains an integrity check only. To run a parser conformance subprocess, see [PROTOCOL.md](PROTOCOL.md); the runner expands fixture storage descriptors and compares the complete JSON projection.
