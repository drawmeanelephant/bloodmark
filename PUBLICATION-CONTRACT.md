# Blood Mark publication profile v1

Candidate decisions for both hosts. The profile name is logical. Neither host currently promises a CLI flag for it. This contract leaves existing Boris discovery, graph exports and output behavior unchanged.

## Snapshot and ownership

Select this profile explicitly. Walk the input root once, in ascending unsigned UTF-8 relative-path order, including hidden directories. Reject symlinked directories and symlinked source files. Only asset references may follow a file symlink, and only to a regular file inside the snapshot. Keep the authored logical path as its identity. Freeze the bytes before validation and use those bytes for copying. Keep output and staging outside the input root.

Each lowercase `.bmark` under the top-level `includes/` directory must declare a Fragment. All other lowercase `.bmark` files must declare a Document. Reject any lowercase `.md`, `.mdx`, `.textile` or `.cook` source in this profile with EPATH. Other files are inert unless referenced as assets. This keeps the existing whole-tree selectors independent. Parse and schema-check even unused fragments and check their direct needs and include paths. Check heading order, note scope and fragment targets only in expanded pages. Unreachable fragments contribute no graph nodes or edges.

The host adapter supplies frozen bytes and receives the validated body and provenance per page, one dependency graph and source registry per site, and ordered diagnostics. It renders from resolved IR and stages the complete tree for the candidate replacement/recovery state machine below. No fallback to a different profile on rejection. Inspection artifacts do not enter the public tree.

## Replacement and recovery — candidate

This state machine is a proposal for independent review, not a claim that either host implements it. It covers process interruption, not power-loss durability; file and directory sync requirements remain a host-capability review. Two renames also do not promise continuous availability at the output pathname for concurrent readers.

For output directory `O` named `site`, use sibling paths `S = .site.bloodmark-stage` and `B = .site.bloodmark-backup` in the same parent and filesystem. The output must not be a filesystem root. These names are reserved by this profile and must not hold unrelated content. When present, all three paths must be real directories rather than symlinks, and all must remain outside the input root. A host-owned lock must exclude concurrent publishers for the same `O`; the lock mechanism remains part of the host-capability review.

Before every build, run the recovery table below. If recovery fails, do not start a build. After recovery, build the complete new tree under `S` while leaving `O` untouched. Any validation, rendering, or staging-write failure before the commit point removes `S` and leaves the last good `O` byte-for-byte and path-for-path unchanged.

Commit in this order:

1. If `O` exists, rename it to `B`. If this fails, remove `S` and leave `O` unchanged.
2. Rename `S` to `O`. This is the commit point. If it fails and no backup exists, remove `S`. If a backup exists, attempt to rename `B` back to `O`, then remove `S` after successful restoration. If restoration fails, leave `B` and `S` in place for the next recovery and report a host invocation error.
3. Remove `B`. Interruption during recursive cleanup can leave a partial backup, but cannot alter the complete new `O`.

Before the commit point, a host failure produces no new publication tree. After it, the complete new tree is retained; backup-cleanup errors are host invocation errors, not validation failures, and must not trigger a rollback to the old tree. Legacy publication profiles do not use this state machine.

Startup recovery uses only the presence of `O`, `S`, and `B`:

| State at startup | Required recovery |
|---|---|
| `B` absent, with any `O` or `S` state | Remove `S` if present and preserve `O`. This discards an uncommitted stage, including during a first publication with no prior `O`. |
| `B` present and `O` absent | Rename `B` to `O`, then remove `S` if present. This restores the last good tree after interruption before the commit point. |
| `B` and `O` present, `S` absent | Remove `B` and preserve `O`. The atomic install already committed the complete new tree. |
| `B`, `O`, and `S` all present | Fail closed for manual inspection. This state is unreachable through the defined commit sequence and must not be cleaned up speculatively. |

A failed recovery leaves the evidence needed for a later retry and prevents a new build. Recovery must not follow symlinks or delete unrelated paths.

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

For the conformance adapter use exit 0 on success and 1 on content failure. Serialize diagnostics as a compact UTF-8 JSON array with one final LF, object fields in order `code,path,start,end,message`, escaping strings as in the IR contract. Sort by path bytes, numeric start, code bytes, message bytes, then numeric end. Use root-relative paths. The fixture adapter captures this stream from stderr and keeps stdout empty. Host invocation errors are harness failures. The starter fixture fixes one semantic message. Remaining exact message strings, CLI bindings, and host integration of the candidate shell and CSS still require review and tests. The candidate replacement/recovery state machine above also requires independent review and interruption tests before it can be frozen.
