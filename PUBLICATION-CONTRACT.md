# Blood Mark publication profile v1

Contract baseline for both hosts, frozen at revision `bloodmark-m0-freeze-1` with contract and fixture hashes in `FREEZE.json`. The logical profile identifier is `publication-v1`. A host binding that selects this profile MUST select `publication-v1` explicitly and MUST NOT alter legacy discovery, graph exports or output defaults. The conformance adapter protocol under [Publication diagnostics](#publication-diagnostics) is the normative host invocation surface for the publication fixtures. This contract leaves existing Boris discovery, graph exports and output behavior unchanged.

## Snapshot and ownership

Select this profile explicitly. Walk the input root once, in ascending unsigned UTF-8 relative-path order, including hidden directories. Reject symlinked directories and symlinked source files. Only asset references may follow a file symlink, and only to a regular file inside the snapshot. Keep the authored logical path as its identity. Freeze the bytes before validation and use those bytes for copying. Keep output and staging outside the input root.

Each lowercase `.bmark` under the top-level `includes/` directory must declare a Fragment. All other lowercase `.bmark` files must declare a Document. Reject any lowercase `.md`, `.mdx`, `.textile` or `.cook` source in this profile with EPATH. Other files are inert unless referenced as assets. This keeps the existing whole-tree selectors independent. Parse and schema-check even unused fragments and check their direct needs and include paths. Check heading order, note scope and fragment targets only in expanded pages. Unreachable fragments contribute no graph nodes or edges.

The host adapter supplies frozen bytes and receives the validated body and provenance per page, one dependency graph and source registry per site, and ordered diagnostics. It renders from resolved IR and stages the complete tree for the replacement/recovery state machine below. No fallback to a different profile on rejection. Inspection artifacts do not enter the public tree.

## Replacement and recovery

The [independent static review](acceptance/RECOVERY-REVIEW.md) and its approved resolutions apply to this section. This is not a claim that either host implements the state machine. It covers logical process interruption, not power-loss durability; file and directory sync requirements remain a host-capability review. Two renames also do not promise continuous availability at the output pathname for concurrent readers.

### Paths, locking, and preflight

For output directory `O` named `site`, use sibling paths `S = .site.bloodmark-stage` and `B = .site.bloodmark-backup` in the same parent and filesystem. The output must not be a filesystem root, and all three paths must remain outside the input root. These names are reserved by this profile.

The presence-only recovery model has a closed-world precondition: while the canonical per-`O` lock is held, only that publisher may mutate `O`, `S`, or `B`, and any `B` presented for restoration must be the complete backup created by the commit sequence below. Arbitrary pre-existing or externally modified reserved content is outside this model; presence alone cannot establish its provenance.

Acquire the canonical per-`O` lock before path preflight or recovery, and hold it through recovery, build, commit, and backup cleanup. The lock mechanism remains host-capability work, but this ordering is required. A contender that cannot acquire the lock must not mutate any path or start a build and returns the `lock-contention` outcome below.

Before any mutation, preflight all of `O`, `S`, and `B` with an `lstat`-style operation that does not follow symlinks. Presence means that this operation finds an entry, including a dangling symlink. Every present entry must be a real directory. If any entry has another type, return `recovery-error` with operation `path-preflight`, perform zero filesystem mutations, and do not start a build. Only after every path passes may recovery apply the presence table below.

Recursive stage and backup cleanup must also use no-follow traversal. Before removing a tree, inspect every entry without following links. A symlink or non-regular entry makes that cleanup fail without mutating the tree; never traverse the link or delete unrelated content. During a build this is a `host-error`; during recovery it is a `recovery-error`. The operation is `stage-cleanup` or `backup-cleanup` as applicable.

### Build, commit, and cleanup

After locking and preflight, run the recovery table below. A recovery-only invocation stops after the table and its snapshot barrier; a normal invocation then builds the complete new tree under `S` while leaving `O` untouched. Validation failure is a content failure. Rendering and staging-write failures are host errors with operations `render` and `stage-write`. Any of these failures before the commit point attempts to remove `S` and leave the last good `O` byte-for-byte and path-for-path unchanged. During these mandated pre-commit failure cleanups, an absent `S` is a successful no-op: `stage-cleanup` emits attempt and complete events and preserves the pending content or host outcome. If cleanup otherwise fails, the precedence rule below applies.

Commit in this order:

1. If `O` exists, rename it to `B` using operation `backup-rename`. If this fails, attempt to remove `S`. Successful cleanup leaves `O` unchanged and returns `host-error` for `backup-rename`.
2. Rename `S` to `O` using operation `install-rename`. This is the commit point. If it fails and no backup exists, attempt to remove `S`. If a backup exists, attempt to rename `B` back to `O` using operation `rollback-rename`, then remove `S` after successful restoration. If restoration fails, stop, return `host-error` for `rollback-rename`, and leave `B` and `S` in place for the next recovery.
3. Remove `B` using operation `backup-cleanup`. Interruption during recursive cleanup can leave a partial backup, but cannot alter the complete new `O`.

After any failed build operation other than content validation, return `host-error` for the failed operation after performing its mandated cleanup or rollback. This includes `install-rename`; if `rollback-rename` itself fails, return `host-error` for `rollback-rename` immediately. A cleanup failure supersedes that outcome as specified below. A successful recovery-only invocation returns `success` with exit 0, empty stdout and stderr, and no build.

If mandated cleanup fails, stop immediately, leave the remaining evidence in place, and prevent another build until successful recovery. The cleanup error supersedes the pending content or host outcome and is the only error record emitted for that invocation. Thus a stage-cleanup failure uses operation `stage-cleanup`, and a post-commit backup-cleanup failure uses operation `backup-cleanup`; neither may be misreported as success or content failure.

Before the commit point, a host failure produces no new publication tree at `O`. After it, the complete new tree is retained, and backup-cleanup errors must not trigger a rollback to the old tree. Legacy publication profiles do not use this state machine.

### Startup recovery

After locking and successful path preflight, recovery uses only the presence of `O`, `S`, and `B`:

| State at startup | Required recovery |
|---|---|
| `B` absent, with any `O` or `S` state | Remove `S` if present and preserve `O`. This discards an uncommitted stage, including during a first publication with no prior `O`. |
| `B` present and `O` absent | Rename `B` to `O` using operation `restore-backup`, then remove `S` if present. This restores the last good tree after interruption before the commit point. |
| `B` and `O` present, `S` absent | Remove `B` and preserve `O`. The atomic install already committed the complete new tree. |
| `B`, `O`, and `S` all present | Return `recovery-error` with operation `unexpected-state`, with zero mutations and no build. This state is unreachable through the defined commit sequence and must not be cleaned up speculatively. |

Stop at the first failed recovery action. A failed recovery leaves the evidence needed for a later retry, returns `recovery-error` for that action, and prevents a new build. Recovery must not follow symlinks or delete unrelated paths.

### Outcomes and streams

Every invocation keeps stdout empty. Content diagnostics and host records use compact UTF-8 JSON with one final LF and string escaping as in the IR contract. Scenario expectations pin the exact bytes.

| Logical outcome | Process exit | stderr |
|---|---:|---|
| `success` | 0 | Empty, or the exact warning diagnostic array permitted below. |
| `content-failure` | 1 | The exact content diagnostic array, without warnings. |
| `host-error` | 2 | One host record with `kind` set to `host-error`. |
| `recovery-error` | 2 | One host record with `kind` set to `recovery-error`. |
| `lock-contention` | 2 | One host record with `kind` set to `lock-contention`, operation `lock-acquire`, and message `publication is already locked`. |
| `interrupted` | Normalized by the recovery runner; capture the raw status | Capture the partial bytes and pin them in the deterministic fault scenario. A timeout is not interruption injection. |

A host record is one JSON object with fields in order `kind`, `operation`, `message`. For `host-error`, the message is exactly `host operation failed: OPERATION`. For `recovery-error`, it is exactly `recovery operation failed: OPERATION`. `OPERATION` is the scenario-pinned logical operation ID, such as `path-preflight`, `render`, `stage-write`, `backup-rename`, `install-rename`, `rollback-rename`, `restore-backup`, `stage-cleanup`, `backup-cleanup`, or `unexpected-state`. Records contain no local paths or operating-system error strings.

Expected injected host, recovery, and lock outcomes pass when their normalized status, raw status where portable, streams, complete trees, and operation trace match the scenario. Only an unexpected host error is a harness failure. The versioned multi-invocation scenario protocol is defined in [the acceptance guide](acceptance/README.md#recovery-scenario-protocol).

## Routes

Use origin-root hosting with no base prefix. Page ID is explicit and independent of filename. ID `journal/first` maps to output `journal/first/index.html` and URL `/journal/first/`. Apply this rule to every ID, including `index`. Append `#` and the exact resolved heading ID only for a nonempty fragment. Duplicate page IDs fail on the later declaration in snapshot order. There is no index alias, automatic redirect or implicit home page.

Copy each referenced asset once to `_assets/` followed by its exact logical path. For the URL, prefix a slash and percent-encode each segment's UTF-8 bytes except ASCII letters, digits and `-._~`, using uppercase hexadecimal. Slash separators remain literal. Never decode authored percent signs. For example, `asset:img/a & 雪%20.png` becomes `/_assets/img/a%20%26%20%E9%9B%AA%2520.png`. The island URL is `/_bloodmark/islands-v1.js`. Page IDs cannot enter either reserved directory. Reject output paths that would alias on the target filesystem or require a file to be a directory. Never overwrite one asset with another.

Validate Markdown destinations after CommonMark escape and entity processing, before a renderer performs URI encoding. Local destinations use SPEC section 5. External destinations use the ASCII URI grammar of RFC 3986 with the following restrictions. Schemes are literal lowercase. HTTP(S) requires `//`, a nonempty host, no userinfo and, if present, a decimal port 1–65535. Mailto accepts a single address with one literal @, nonempty local and domain parts, no authority, query or fragment. Reject whitespace, controls, backslashes, malformed percent escapes and percent-encoded ASCII controls. Preserve external spelling exactly. Source URLs use the same external rules. Warn once per distinct external spelling across the site, choosing the first original path and byte offset, ordered by path bytes then start offset. No network lookup occurs.

A Markdown destination diagnostic or warning range is the decoded source range of the destination content (inside its parentheses, or inside its angle brackets when present), mapped through the literal's decoded source map. A structured `Source.url` range is its string literal including quotes. Markdown headings use the generated-ID algorithm in SPEC section 4: ASCII-lowercase the CommonMark plain text, replace each maximal run of characters that are not ASCII alphanumeric with `-`, and trim leading and trailing `-`. Generated IDs may start with a digit; an empty result or a result longer than 64 bytes fails. Generated-ID failures report `EHEADING` at the heading's CommonMark source range (for an ATX heading, the heading line excluding its line ending; for a setext heading, its text and underline lines excluding line endings), mapped through the decoded source map. Raw HTML reports `EHTML` for each raw HTML node at that node's CommonMark source range, excluding the line ending.

## Publication diagnostics

Process phases in the following order. Finish the current phase across files, stopping before the next phase if any error occurs. Emit independent violations once per original (path, start, end, code, message), suppressing dependent checks on invalid values. Use the syntax-only contract's first diagnostic per file. On a failed build omit warnings. On success emit warnings only.

1. Discovery and snapshot paths (EPATH).
2. File envelope, lexing and syntax (EUTF8, ELEX, ELIMIT, ESYNTAX).
3. Root location (EINCLUDE), array limits (ELIMIT), closed records and scalar types (ETYPE, or ECOMPONENT within a component), duplicate page IDs (EPATH) and source IDs (ECITATION).
4. Include target, cycle and depth checks (EINCLUDE). Stop descent on the offending edge.
5. Content validation including HTML (EHTML), recipe adaptation (ERECIPE), component bounds (ECOMPONENT), heading order and ID conflicts (EHEADING), footnotes (ENOTE), citation resolution (ECITATION), paths and assets (EPATH), URLs and page or fragment resolution (ELINK).
6. Exact needs comparison (ENEED), including duplicate and sort checks deferred from schema validation. Report a missing need at its first use, an unused or duplicate need at its declaration and a sorting inversion at the later item.

Use the original value span including quotes for a structured literal. Point to the later name for duplicate or unknown fields, the enclosing record for missing fields, the opening and closing array delimiters inclusive for an invalid array length, and the triggering directive for an include failure. For Markdown ranges apply the decoded source map. Duplicate source IDs produce ECITATION at the later ID literal in snapshot and source order with message `duplicate source ID`. Missing H1 points to the body array. A mismatched structured H1 points to its text value with the exact message `first heading text must equal the document title`. Include chains remain in provenance and do not change the diagnostic path.

Within a component record, closed-record and type failures use ECOMPONENT in phase 3: a missing field points to the enclosing component record, an unknown or duplicate field points to its name token (the later occurrence for a duplicate), and a wrong scalar or array type points to the value span. Phase 5 component content failures use ECOMPONENT as well: enum, nonempty, duplicate choice text and alt/decorative failures point to the offending value literal (the `alt` value for alt/decorative failures and the later duplicate `text` value for duplicate choice text); Slider and Quiz length bounds and the Quiz exactly-one-correct rule point to the `items` or `choices` array span from `[` through `]` inclusive. A missing asset file reports EPATH at the first occurrence of the referencing value literal. An unlisted asset reports ENEED at its first use in phase 6 like any other missing need. Invalid or missing component field values suppress dependent content, asset and need checks.

For the conformance adapter use exit 0 on success, 1 on content failure, and 2 for the host, recovery, and lock outcomes defined above. Serialize content diagnostics as a compact UTF-8 JSON array with one final LF, object fields in order `code,path,start,end,message`, escaping strings as in the IR contract. Sort by path bytes, numeric start, code bytes, message bytes, then numeric end. Use root-relative paths. The fixture adapter captures this stream from stderr and keeps stdout empty; a successful build's array contains only warning records or is empty, and a failed build's array contains only error records and omits warnings.

Every content message pinned by a fixture in `publication-cases/cases/` is normative: an implementation MUST emit the exact reviewed message, and adding a new diagnostic condition or changing a message requires a reviewed fixture before implementation. Conditions without a reviewed fixture, including the exact messages for unused, duplicate and out-of-order needs, remain unpinned and are not fixed by this table. Uppercase tokens below are placeholders replaced by the decoded value; all other characters are literal.

| Condition | Code | Exact message |
|---|---|---|
| Duplicate heading, endnote or generated ID | EHEADING | `duplicate heading or endnote id "ID"` |
| First heading text mismatch | EHEADING | `first heading text must equal the document title` |
| Empty generated heading ID | EHEADING | `generated heading id is empty` |
| Generated heading ID over 64 bytes | EHEADING | `generated heading id exceeds 64 bytes` |
| Duplicate page ID | EPATH | `duplicate page id "ID"` |
| Duplicate source ID | ECITATION | `duplicate source ID` |
| Missing citation source | ECITATION | `citation source "ID" is not declared` |
| Include cycle | EINCLUDE | `include cycle detected` |
| Missing need | ENEED | `missing need "NEED" required by expanded page` |
| Missing page or fragment heading | ELINK | `page "ID" has no heading "FRAGMENT"` |
| Missing recipe reference target | ELINK | `recipe reference target "ID" not found in the page graph` |
| Invalid recipe reference page ID | ELINK | `recipe reference target "ID" is not a valid page id` |
| Unsafe URL scheme | ELINK | `URL scheme "SCHEME" is not allowed` |
| Protocol-relative URL | ELINK | `protocol-relative URL is not allowed` |
| Relative URL | ELINK | `relative URL is not allowed` |
| Local link query | ELINK | `local link must not contain a query` |
| Raw HTML node | EHTML | `raw HTML is forbidden` |
| Remote image URL | ELINK | `image destination must use asset:` |
| External URL warning | WEXTERNAL | `external URL is unverified` |
| Missing component field | ECOMPONENT | `missing field "FIELD"` |
| Unknown component field | ECOMPONENT | `unknown field "FIELD"` |
| Duplicate component field | ECOMPONENT | `duplicate field "FIELD"` |
| Wrong component scalar type | ECOMPONENT | `field "FIELD" must be a string` or `field "FIELD" must be a boolean` |
| Wrong component array type | ECOMPONENT | `field "FIELD" must be an array` |
| Callout kind enum | ECOMPONENT | `Callout kind must be note, tip, info, warning, or danger` |
| Nonempty component field | ECOMPONENT | `COMPONENT FIELD must be nonempty` |
| Slider length bounds | ECOMPONENT | `Slider items must contain 2 through 20 slides` |
| Quiz length bounds | ECOMPONENT | `Quiz choices must contain 2 through 10 choices` |
| Quiz correct count | ECOMPONENT | `Quiz must have exactly one correct choice` |
| Duplicate quiz choice text | ECOMPONENT | `duplicate quiz choice text "TEXT"` |
| Decorative figure has nonempty alt | ECOMPONENT | `decorative figure requires empty alt` |
| Non-decorative figure has empty alt | ECOMPONENT | `non-decorative figure requires nonempty alt` |
| Missing asset file | EPATH | `asset file "PATH" does not exist` |

The nonempty component message forms pinned so far are `Callout title must be nonempty`, `Callout text must be nonempty`, `Figure caption must be nonempty`, `Comparison caption must be nonempty`, `Slider label must be nonempty`, `Quiz question must be nonempty`, `Slide caption must be nonempty` and `Choice text must be nonempty`.

Host CLI bindings and host integration of the shell and CSS remain implementation gates for issue #3. The replacement/recovery state machine has an independent static review and active startup, clean-build and pre-commit failure scenario packs; commit/rollback, interruption, invalid-type, concurrency and host-capability tests remain open gates for issue #3. These fixtures are contract expectations, not implementation conformance evidence.
