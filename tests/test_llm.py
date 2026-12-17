import json
import subprocess
import unittest

import llm
from llm import LLMError


class Proc:
    def __init__(self, stdout="", stderr="", returncode=0):
        self.stdout, self.stderr, self.returncode = stdout, stderr, returncode


class RunClaudeTest(unittest.TestCase):
    def test_returns_result_and_flags(self):
        calls = []

        def runner(cmd, **kw):
            calls.append((cmd, kw))
            return Proc(json.dumps({"result": "{\"a\":1}"}))

        out = llm.run_claude("프롬프트", "sonnet", 120, runner=runner, enabled=True)
        self.assertEqual(out, "{\"a\":1}")
        cmd, kw = calls[0]
        self.assertEqual(cmd[1:], ["-p", "--model", "sonnet", "--tools", "", "--max-turns", "1",
                                   "--output-format", "json", "--setting-sources", "project",
                                   "--strict-mcp-config", "--permission-mode", "dontAsk"])
        self.assertEqual(kw["input"], "프롬프트")
        self.assertEqual(kw["timeout"], 120)
        self.assertEqual(kw["encoding"], "utf-8")
        self.assertTrue(kw["text"])

    def test_not_logged_in_is_auth(self):
        runner = lambda cmd, **kw: Proc("Not logged in · Please run /login", "", 1)
        with self.assertRaises(LLMError) as cm:
            llm.run_claude("p", "sonnet", 120, runner=runner, enabled=True)
        self.assertEqual(cm.exception.kind, "auth")

    def test_not_logged_in_in_stderr_is_auth(self):
        runner = lambda cmd, **kw: Proc("", "Not logged in", 1)
        with self.assertRaises(LLMError) as cm:
            llm.run_claude("p", "sonnet", 120, runner=runner, enabled=True)
        self.assertEqual(cm.exception.kind, "auth")

    def test_timeout(self):
        def runner(cmd, **kw):
            raise subprocess.TimeoutExpired(cmd, kw["timeout"])
        with self.assertRaises(LLMError) as cm:
            llm.run_claude("p", "sonnet", 1, runner=runner, enabled=True)
        self.assertEqual(cm.exception.kind, "timeout")

    def test_missing_executable_is_exit(self):
        def runner(cmd, **kw):
            raise FileNotFoundError(2, "지정된 파일을 찾을 수 없습니다", "claude")
        with self.assertRaises(LLMError) as cm:
            llm.run_claude("p", "sonnet", 120, runner=runner, enabled=True)
        self.assertEqual(cm.exception.kind, "exit")

    def test_nonzero_exit(self):
        runner = lambda cmd, **kw: Proc("", "boom", 2)
        with self.assertRaises(LLMError) as cm:
            llm.run_claude("p", "sonnet", 120, runner=runner, enabled=True)
        self.assertEqual(cm.exception.kind, "exit")

    def test_bad_output(self):
        for out in ("not json", json.dumps({"x": 1}), json.dumps({"result": 3})):
            runner = lambda cmd, _o=out, **kw: Proc(_o)
            with self.assertRaises(LLMError) as cm:
                llm.run_claude("p", "sonnet", 120, runner=runner, enabled=True)
            self.assertEqual(cm.exception.kind, "bad_output", out)


class ParseJsonBlockTest(unittest.TestCase):
    def test_plain(self):
        self.assertEqual(llm.parse_json_block("앞말 {\"a\":1} 뒷말")["a"], 1)

    def test_fence_and_nested(self):
        t = "설명\n```json\n{\"a\": {\"b\": \"}\"}, \"c\": [1]}\n```\n끝 {\"z\":0}"
        self.assertEqual(llm.parse_json_block(t), {"a": {"b": "}"}, "c": [1]})

    def test_bad(self):
        for t in ("괄호 없음", "{\"a\": 1", "{not json}"):
            with self.assertRaises(LLMError) as cm:
                llm.parse_json_block(t)
            self.assertEqual(cm.exception.kind, "bad_output")


if __name__ == "__main__":
    unittest.main()
