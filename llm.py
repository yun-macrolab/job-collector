"""`claude -p` 래퍼: 도구 끈 단발 호출, 응답 JSON의 result 추출."""
import json
import shutil
import tempfile
import subprocess


class LLMError(Exception):
    """kind: auth | timeout | bad_output | exit"""

    def __init__(self, kind: str, detail: str = ""):
        super().__init__(f"{kind}: {detail}" if detail else kind)
        self.kind = kind
        self.detail = detail


def _cmd(model: str) -> list:
    exe = shutil.which("claude") or "claude"  # Windows에서는 claude.cmd로 잡힐 수 있음
    return [exe, "-p", "--model", model, "--tools", "", "--max-turns", "1",
            "--output-format", "json", "--setting-sources", "project",
            "--strict-mcp-config", "--permission-mode", "dontAsk"]


def _short(s: str, n: int = 300) -> str:
    return " ".join((s or "").split())[:n]


def run_claude(prompt: str, model: str, timeout: int, runner=subprocess.run, *, enabled=False) -> str:
    if not enabled:
        raise LLMError("disabled")
    try:
        with tempfile.TemporaryDirectory(prefix="job-ai-") as cwd:
            proc = runner(_cmd(model), input=prompt, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=timeout, cwd=cwd)
    except subprocess.TimeoutExpired:
        raise LLMError("timeout", f"{timeout}s")
    except OSError as e:  # claude가 PATH에 없음·.cmd 미해결 등 -> 일일 실행을 멈추지 않게
        raise LLMError("exit", str(e))
    out, err = proc.stdout or "", proc.stderr or ""
    if "Not logged in" in out or "Not logged in" in err:
        raise LLMError("auth", "Not logged in")
    if proc.returncode != 0:
        raise LLMError("exit", f"code {proc.returncode}: {_short(err or out)}")
    try:
        data = json.loads(out)
    except ValueError:
        raise LLMError("bad_output", "stdout JSON 아님: " + _short(out))
    res = data.get("result") if isinstance(data, dict) else None
    if not isinstance(res, str):
        raise LLMError("bad_output", "result 필드 없음")
    return res


def _balanced_end(text: str, start: int) -> int:
    """text[start] == '{' 에서 짝이 맞는 '}' 위치. 문자열 안 괄호는 무시. 없으면 -1."""
    depth, in_str, esc = 0, False, False
    for i in range(start, len(text)):
        c = text[i]
        if in_str:
            if esc:
                esc = False
            elif c == "\\":
                esc = True
            elif c == '"':
                in_str = False
        elif c == '"':
            in_str = True
        elif c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return i
    return -1


def parse_json_block(text: str) -> dict:
    """응답에서 첫 번째 균형 잡힌 {...} 블록을 dict로. 코드 펜스(```json)도 그대로 통과."""
    text = text or ""
    start = text.find("{")
    if start < 0:
        raise LLMError("bad_output", "JSON 블록 없음")
    end = _balanced_end(text, start)
    if end < 0:
        raise LLMError("bad_output", "JSON 괄호 불균형")
    try:
        obj = json.loads(text[start:end + 1])
    except ValueError as e:
        raise LLMError("bad_output", f"JSON 해석 실패: {e}")
    if not isinstance(obj, dict):
        raise LLMError("bad_output", "JSON 객체 아님")
    return obj
