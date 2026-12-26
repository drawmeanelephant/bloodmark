# Blood Mark publication profile v1

Candidate decisions for both hosts. The profile name is logical. Neither host currently promises a CLI flag for it. This contract leaves existing Boris discovery, graph exports and output behavior unchanged.

## Snapshot and ownership

Select this profile explicitly. Walk the input root once, in ascending unsigned UTF-8 relative-path order, including hidden directories. Reject symlinked directories and symlinked source files. Only asset references may follow a file symlink, and only to a regular file inside the snapshot. Keep the authored logical path as its identity. Freeze the bytes before validation and use those bytes for copying. Keep output and staging outside the input root.

Each lowercase `.bmark` under the top-level `includes/` directory must declare a Fragment. All other lowercase `.bmark` files must declare a Document. Reject any lowercase `.md`, `.mdx`, `.textile` or `.cook` source in this profile with EPATH. Other files are inert unless referenced as assets. This keeps the existing whole-tree selectors independent. Parse and schema-check even unused fragments and check their direct needs and include paths. Check heading order, note scope and fragment targets only in expanded pages. Unreachable fragments contribute no graph nodes or edges.

The host adapter supplies frozen bytes and receives the validated body and provenance per page, one dependency graph and source registry per site, and ordered diagnostics. It renders from resolved IR, stages the complete tree, then replaces the last good publication atomically. No fallback to a different profile on rejection. Inspection artifacts do not enter the public tree.

## Routes

Use origin-root hosting with no base prefix. Page ID is explicit and independent of filename. ID `journal/first` maps to output `journal/first/index.html` and URL `/journal/first/`. Apply this rule to every ID, including `index`. Append `#` and the exact resolved heading ID only for a nonempty fragment. Duplicate page IDs fail on the later declaration in snapshot order. There is no index alias, automatic redirect or implicit home page.

Copy each referenced asset once to `_assets/` followed by its exact logical path. For the URL, prefix a slash and percent-encode each segment's UTF-8 bytes except ASCII letters, digits and `-._~`, using uppercase hexadecimal. Slash separators remain literal. Never decode authored percent signs. For example, `asset:img/a & 雪%20.png` becomes `/_assets/img/a%20%26%20%E9%9B%AA%2520.png`. The island URL is `/_bloodmark/islands-v1.js`. Page IDs cannot enter either reserved directory. Reject output paths that would alias on the target filesystem or require a file to be a directory. Never overwrite one asset with another.

Validate Markdown destinations after CommonMark escape and entity processing, before a renderer performs URI encoding. Local destinations use SPEC section 5. External destinations use the ASCII URI grammar of RFC 3986 with the following restrictions. Schemes are literal lowercase. HTTP(S) requires `//`, a nonempty host, no userinfo and, if present, a decimal port 1–65535. Mailto accepts a single address with one literal @, nonempty local and domain parts, no authority, query or fragment. Reject whitespace, controls, backslashes, malformed percent escapes and percent-encoded ASCII controls. Preserve external spelling exactly. Source URLs use the same external rules. Warn once per distinct external spelling across the site, choosing the first original path and offset. No network lookup occurs.

## Publication diagnostics

Process phases in the following order. Finish the current phase across files, stopping before the next phase if any error occurs. Emit independent violations once per original (path, start, end, code, message), suppressing dependent checks on invalid values. Use the syntax-only contract's first diagnostic per file. On a failed build omit warnings. On success emit warnings only.

1. Discovery and snapshot paths (EPATH).
2. File envelope, lexing and syntax (EUTF8, ELEX, ELIMIT, ESYNTAX).
3. Root location (EINCLUDE), array limits (ELIMIT), closed records and scalar types (ETYPE, or ECOMPONENT within a component), duplicate page IDs (EPATH) and source IDs (ECITATION).
4. Include target, cycle and depth checks (EINCLUDE). Stop descent on the offending edge.
5. Content validation including HTML (EHTML), recipe adaptation (ERECIPE), component bounds (ECOMPONENT), heading order and ID conflicts (EHEADING), footnotes (ENOTE), citation resolution (ECITATION), paths and assets (EPATH), URLs and page or fragment resolution (ELINK).
6. Exact needs comparison (ENEED), including duplicate and sort checks deferred from schema validation. Report a missing need at its first use, an unused or duplicate need at its declaration and a sorting inversion at the later item.

Use the original value span including quotes for a structured literal. Point to the later name for duplicate or unknown fields, the enclosing record for missing fields, the opening and closing array delimiters inclusive for an invalid array length, and the triggering directive for an include failure. For Markdown ranges apply the decoded source map. Duplicate source IDs produce ECITATION at the later ID literal in snapshot and source order with message `duplicate source ID`. Missing H1 points to the body array. A mismatched structured H1 points to its text value with the exact message `first heading text must equal the document title`. Include chains remain in provenance and do not change the diagnostic path.

For the conformance adapter use exit 0 on success and 1 on content failure. Serialize diagnostics as a compact UTF-8 JSON array with one final LF, object fields in order `code,path,start,end,message`, escaping strings as in the IR contract. Sort by path bytes, numeric start, code bytes, message bytes, then numeric end. Use root-relative paths. The fixture adapter captures this stream from stderr and keeps stdout empty. Host invocation errors are harness failures. The starter fixture fixes one semantic message. Remaining exact message strings, CLI bindings, host integration of the candidate shell and CSS, and interrupted-publication recovery still require review and tests.
