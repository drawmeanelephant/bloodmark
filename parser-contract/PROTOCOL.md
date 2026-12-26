# Parser subprocess protocol

`conformance.py` starts the parser once for each fixture. It sends that fixture's
complete source bytes to the child process on standard input. The child must
write exactly one UTF-8 JSON value to standard output and exit with status 0.
Standard error is reserved for implementation diagnostics and is ignored on
success. A nonzero exit, invalid UTF-8/JSON, duplicate JSON object keys, extra
output after the JSON value, or a projection mismatch fails that fixture.

The JSON value must be exactly the fixture's expanded `expect`: either a
diagnostic object or the complete test projection described in `README.md`.
Object key order is ignored, but missing and extra keys fail. Array order is
significant. JSON scalar types are exact: `true`, `1`, and `1.0` are distinct.
There is no partial-output or skip status. Every case in the manifest is run;
the runner exits 0 only when all cases pass, 1 when one or more parser cases
fail, and 2 when the runner or fixture setup fails.

The parser command is passed as an argument vector, without shell expansion.
For example:

```sh
python3 parser-contract/conformance.py -- ./build/blood-parser --projection-json
```

Use `--self-test` to run the harness's comparator mutations against all
manifest fixtures without starting a parser:

```sh
python3 parser-contract/conformance.py --self-test
```

Each mutation changes the expanded expected projection and must be rejected.
Additional scalar checks ensure Python's loose `True == 1` equality cannot
weaken the JSON comparison.

## Native Blood command

From the Blood Mark project root, with the [host prerequisites](../host-checks/IMPLEMENTATION.md) installed, use a fresh directory for the executable.

```sh
out=$(mktemp -d)
python3 host-checks/implementation.py --parser-out "$out/markprobe"
"$out/markprobe" < acceptance/cases/01-success/source.bmark
python3 parser-contract/conformance.py -- "$out/markprobe"
python3 parser-contract/test_adapter.py "$out/markprobe"
```
