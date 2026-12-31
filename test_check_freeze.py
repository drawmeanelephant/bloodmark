"""Self-tests for the FREEZE.json corpus manifest verifier."""
import json
from pathlib import Path
import tempfile
import unittest

import check_freeze


def manifest(root: Path) -> dict:
    files = {}
    for path in sorted(root.glob("fixtures/**/*"), key=lambda item: item.as_posix()):
        if path.is_file():
            relative = path.relative_to(root).as_posix()
            data = path.read_bytes()
            files[relative] = {"size": len(data), "sha256": check_freeze.digest(data)}
    contracts = {}
    contract = root / "SPEC.md"
    data = contract.read_bytes()
    contracts["SPEC.md"] = {"size": len(data), "sha256": check_freeze.digest(data)}
    return {
        "format": "bloodmark-freeze/1",
        "revision": "test-revision",
        "contracts": contracts,
        "fixture_roots": ["fixtures"],
        "files": files,
        "corpus_sha256": check_freeze.corpus_digest(files),
    }


class FreezeTests(unittest.TestCase):
    def make_root(self):
        temp = tempfile.TemporaryDirectory()
        root = Path(temp.name)
        (root / "fixtures" / "nested").mkdir(parents=True)
        (root / "SPEC.md").write_bytes(b"spec\n")
        (root / "fixtures" / "a.json").write_bytes(b"{}\n")
        (root / "fixtures" / "nested" / "b.txt").write_bytes(b"data\n")
        (root / "FREEZE.json").write_text(json.dumps(manifest(root)), encoding="utf-8")
        return temp, root

    def test_valid_manifest_passes(self):
        temp, root = self.make_root()
        with temp:
            self.assertIn("2 fixture files match test-revision", check_freeze.verify(root))

    def test_changed_contract_fails(self):
        temp, root = self.make_root()
        with temp:
            (root / "SPEC.md").write_bytes(b"changed\n")
            with self.assertRaisesRegex(SystemExit, "contract changed: SPEC.md"):
                check_freeze.verify(root)

    def test_changed_fixture_fails(self):
        temp, root = self.make_root()
        with temp:
            (root / "fixtures" / "a.json").write_bytes(b"[]\n")
            with self.assertRaisesRegex(SystemExit, "fixture corpus differs.*changed=fixtures/a.json"):
                check_freeze.verify(root)

    def test_unlisted_fixture_fails(self):
        temp, root = self.make_root()
        with temp:
            (root / "fixtures" / "extra.txt").write_bytes(b"extra\n")
            with self.assertRaisesRegex(SystemExit, "fixture corpus differs.*unlisted=fixtures/extra.txt"):
                check_freeze.verify(root)

    def test_corpus_digest_fails(self):
        temp, root = self.make_root()
        with temp:
            data = json.loads((root / "FREEZE.json").read_bytes())
            data["corpus_sha256"] = "0" * 64
            (root / "FREEZE.json").write_text(json.dumps(data), encoding="utf-8")
            with self.assertRaisesRegex(SystemExit, "fixture corpus digest differs"):
                check_freeze.verify(root)


if __name__ == "__main__":
    unittest.main()
