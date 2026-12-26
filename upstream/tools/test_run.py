"""Self-tests for the offline subprocess corpus runner."""

from __future__ import annotations

import sys
import io
from contextlib import redirect_stdout, redirect_stderr
import unittest
from pathlib import Path
from unittest.mock import patch

TOOLS = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS))
import run  # noqa: E402


class RunnerTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(redirect_stdout(io.StringIO()))
        self.enterContext(redirect_stderr(io.StringIO()))

    def example(self, markdown: str = "x\n", html: str = "<p>x</p>\n", **extra: object) -> dict:
        return {"markdown": markdown, "html": html, "example": 1, **extra}

    @patch("run.subprocess.run")
    def test_passes_exact_input_and_compares_exact_output_bytes(self, invoke: object) -> None:
        invoke.return_value.returncode = 0
        invoke.return_value.stdout = b"<p>x</p>\n"
        invoke.return_value.stderr = b""
        self.assertEqual(run.run_examples([self.example()], ["parser"], "test"), (1, 0))
        self.assertEqual(invoke.call_args.kwargs["input"], b"x\n")
        self.assertIs(invoke.call_args.kwargs["check"], False)

    @patch("run.subprocess.run")
    def test_byte_difference_is_a_failure(self, invoke: object) -> None:
        invoke.return_value.returncode = 0
        invoke.return_value.stdout = b"<p>x</p>\r\n"
        invoke.return_value.stderr = b""
        self.assertEqual(run.run_examples([self.example()], ["parser"], "test"), (0, 1))

    @patch("run.subprocess.run")
    def test_nonzero_and_unstartable_commands_fail_without_skips(self, invoke: object) -> None:
        invoke.return_value.returncode = 2
        invoke.return_value.stdout = b""
        invoke.return_value.stderr = b"bad option"
        invoke.side_effect = [invoke.return_value, OSError("missing executable")]
        examples = [self.example(), self.example(example=2)]
        self.assertEqual(run.run_examples(examples, ["parser"], "test"), (0, 2))
        self.assertEqual(invoke.call_count, 2)

    def test_disabled_gfm_examples_keep_their_extensions(self) -> None:
        item = self.example(extensions=["tasklist"], disabled=True)
        self.assertEqual(run.command_for(["parser", "--extension", "{extensions}"], item), ["parser", "--extension", "tasklist"])
        disabled_item = self.example(extensions=["disabled"], disabled=True)
        self.assertEqual(run.command_for(["parser", "--extension", "{extensions}"], disabled_item), ["parser"])

    @patch("run.run_examples")
    @patch("run.load_examples")
    @patch("verify.main")
    def test_offline_verification_precedes_any_invocation(self, verify_corpus: object, load: object, execute: object) -> None:
        order: list[str] = []
        verify_corpus.side_effect = lambda: order.append("verify") or 0
        sizes = iter([652, 1, 2, 10, 10])
        load.side_effect = lambda path: order.append("load") or [self.example()] * next(sizes)
        execute.side_effect = lambda *args: order.append("execute") or (len(args[0]), 0)
        self.assertEqual(run.main(["--commonmark-command", "parser", "--strict",
                                   "--gfm-command", "parser", "--gfm"]), 0)
        self.assertEqual(execute.call_args_list[0].args[1], ["parser", "--strict"])
        self.assertEqual(execute.call_args_list[1].args[1], ["parser", "--gfm"])
        self.assertEqual(order[0], "verify")
        self.assertEqual(order.count("execute"), 2)

    @patch("run.run_examples")
    @patch("verify.main")
    def test_verification_failure_stops_before_loading_or_running(self, verify_corpus: object, execute: object) -> None:
        verify_corpus.return_value = 1
        self.assertEqual(run.main(["--commonmark-command", "parser"]), 1)
        execute.assert_not_called()


if __name__ == "__main__":
    unittest.main()
