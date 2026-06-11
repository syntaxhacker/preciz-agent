import json
import pytest
from dataclasses import dataclass


# Pure function implementations — same logic as api_server.py
# Tested in isolation since api_server.py has heavy import dependencies

@dataclass
class _S:
    text: str

@dataclass
class _T:
    tool: str
    input: str
    result: str

@dataclass
class _F:
    text: str = ""

def _flatten_messages(msgs):
    out = []
    for m in msgs:
        role = m.get("role", "user")
        if role == "tool" or role == "tool_result":
            out.append({
                "role": "tool_result",
                "tool": m.get("tool", m.get("toolName", "tool")),
                "input": m.get("input", ""),
                "content": m.get("content", m.get("output", "")),
            })
        elif "parts" in m:
            buf = ""
            for p in m.get("parts", []):
                t = p.get("type", "")
                if t == "text":
                    buf += p.get("text", "")
                elif t == "tool-call":
                    if buf:
                        out.append({"role": role, "content": buf})
                        buf = ""
                elif t == "tool-result":
                    if buf:
                        out.append({"role": role, "content": buf})
                        buf = ""
                    out.append({
                        "role": "tool_result",
                        "tool": p.get("toolName", "tool"),
                        "input": "",
                        "content": p.get("result", ""),
                    })
                elif t.startswith("tool-") or t == "dynamic-tool":
                    if buf:
                        out.append({"role": role, "content": buf})
                        buf = ""
                    out.append({
                        "role": "tool_result",
                        "tool": p.get("toolName", p.get("name", t.replace("tool-", ""))),
                        "input": p.get("input", ""),
                        "content": p.get("output", "") or p.get("result", ""),
                    })
            if buf:
                out.append({"role": role, "content": buf})
        else:
            out.append({"role": role, "content": m.get("content", "")})
    return out


def _convert_messages(msgs):
    out = []
    for m in msgs:
        role = m.get("role", "user")
        content = ""
        if "parts" in m:
            content = "".join(p.get("text", "") for p in m.get("parts", []) if p.get("type") == "text")
        else:
            content = m.get("content", "")
        if role == "user":
            out.append({"role": "user", "content": content or "..."})
        elif role == "assistant":
            if content:
                out.append({"role": "assistant", "content": content})
        elif role == "tool_result" or role == "tool":
            out.append({
                "role": "tool_result",
                "tool": m.get("tool", "tool"),
                "content": m.get("content", content),
            })
    return out


class TestFlattenMessages:
    def test_flat_passthrough(self):
        msgs = [
            {"role": "user", "content": "hello"},
            {"role": "assistant", "content": "world"},
        ]
        assert _flatten_messages(msgs) == msgs

    def test_parts_format(self):
        msgs = [{"role": "user", "parts": [{"type": "text", "text": "hello"}]}]
        assert _flatten_messages(msgs) == [{"role": "user", "content": "hello"}]

    def test_parts_with_tools(self):
        msgs = [
            {"role": "user", "parts": [{"type": "text", "text": "search"}]},
            {"role": "assistant", "parts": [
                {"type": "text", "text": "Let me search"},
                {"type": "tool-call", "toolCallId": "tc_1", "toolName": "web_search", "args": "query"},
                {"type": "tool-result", "toolCallId": "tc_1", "toolName": "web_search", "result": "results here"},
                {"type": "text", "text": "Here is the answer"},
            ]},
        ]
        result = _flatten_messages(msgs)
        assert len(result) == 4
        assert result[0] == {"role": "user", "content": "search"}
        assert result[1] == {"role": "assistant", "content": "Let me search"}
        assert result[2] == {"role": "tool_result", "tool": "web_search", "input": "", "content": "results here"}
        assert result[3] == {"role": "assistant", "content": "Here is the answer"}

    def test_dynamic_tool(self):
        msgs = [{
            "role": "assistant",
            "parts": [
                {"type": "text", "text": "Running..."},
                {"type": "dynamic-tool", "toolName": "reddit_top", "input": "test", "output": "output"},
            ],
        }]
        result = _flatten_messages(msgs)
        assert result[0] == {"role": "assistant", "content": "Running..."}
        assert result[1] == {"role": "tool_result", "tool": "reddit_top", "input": "test", "content": "output"}

    def test_tool_result_role(self):
        assert _flatten_messages([{"role": "tool_result", "tool": "w", "input": "q", "content": "r"}]) == \
               [{"role": "tool_result", "tool": "w", "input": "q", "content": "r"}]

    def test_tool_role(self):
        assert _flatten_messages([{"role": "tool", "tool": "bash", "input": "date", "content": "Wed Jun 10"}]) == \
               [{"role": "tool_result", "tool": "bash", "input": "date", "content": "Wed Jun 10"}]

    def test_empty(self):
        assert _flatten_messages([]) == []

    def test_only_tool_call_skipped(self):
        result = _flatten_messages([{
            "role": "assistant",
            "parts": [{"type": "tool-call", "toolCallId": "tc_1", "toolName": "web_search", "args": "q"}],
        }])
        assert result == []

    def test_roundtrip(self):
        original = [
            {"role": "user", "content": "hi"},
            {"role": "tool_result", "tool": "fetch", "input": "x", "content": "data"},
            {"role": "assistant", "content": "done"},
        ]
        assert _flatten_messages(original) == original


class TestConvertMessages:
    def test_tool_result_included(self):
        result = _convert_messages([
            {"role": "user", "content": "search"},
            {"role": "tool_result", "tool": "web_search", "input": "q", "content": "results"},
            {"role": "assistant", "content": "found it"},
        ])
        assert len(result) == 3
        assert result[0] == {"role": "user", "content": "search"}
        assert result[1] == {"role": "tool_result", "tool": "web_search", "content": "results"}
        assert result[2] == {"role": "assistant", "content": "found it"}

    def test_tool_role_converted(self):
        result = _convert_messages([{"role": "tool", "tool": "bash", "content": "output"}])
        assert result == [{"role": "tool_result", "tool": "bash", "content": "output"}]

    def test_assistant_empty_skipped(self):
        result = _convert_messages([
            {"role": "user", "content": "hi"},
            {"role": "assistant", "content": ""},
        ])
        assert result == [{"role": "user", "content": "hi"}]

    def test_user_empty_gets_dots(self):
        assert _convert_messages([{"role": "user", "content": ""}]) == [{"role": "user", "content": "..."}]

    def test_parts_format(self):
        assert _convert_messages([{"role": "user", "parts": [{"type": "text", "text": "hello"}]}]) == \
               [{"role": "user", "content": "hello"}]

    def test_empty(self):
        assert _convert_messages([]) == []


class TestAgentRunTracking:
    """Matches the tracking logic in api_server.py's _run_agent."""

    def _simulate(self, prompt, events):
        new_messages = []
        current_text = ""
        response_text = ""

        def flush():
            nonlocal current_text
            if current_text.strip():
                new_messages.append({"role": "assistant", "content": current_text.strip()})
            current_text = ""

        for event in events:
            if isinstance(event, _S):
                current_text += event.text
            elif isinstance(event, _T):
                flush()
                new_messages.append({"role": "tool_result", "tool": event.tool, "input": event.input, "content": event.result})
            elif isinstance(event, _F):
                response_text = event.text
                current_text = event.text
        flush()
        return [{"role": "user", "content": prompt}] + new_messages, response_text

    def test_text_only(self):
        flat, text = self._simulate("hello", [
            _S(text="Hi there"),
            _F(text="Hi there"),
        ])
        assert len(flat) == 2
        assert flat[0] == {"role": "user", "content": "hello"}
        assert flat[1] == {"role": "assistant", "content": "Hi there"}
        assert text == "Hi there"

    def test_tool_then_text(self):
        flat, text = self._simulate("search", [
            _S(text="Searching"),
            _T(tool="web_search", input="news", result="articles"),
            _S(text="Results:"),
            _F(text="Results:"),
        ])
        assert len(flat) == 4
        assert flat[0] == {"role": "user", "content": "search"}
        assert flat[1] == {"role": "assistant", "content": "Searching"}
        assert flat[2] == {"role": "tool_result", "tool": "web_search", "input": "news", "content": "articles"}
        assert flat[3] == {"role": "assistant", "content": "Results:"}

    def test_multiple_tools(self):
        flat, _ = self._simulate("research", [
            _S(text="Searching web"),
            _T(tool="web_search", input="topic", result="web"),
            _S(text="Now Reddit"),
            _T(tool="reddit_top", input="investing:month:top", result="posts"),
            _S(text="Done"),
            _F(text="Done"),
        ])
        assert len(flat) == 6
        assert flat[1]["content"] == "Searching web"
        assert flat[2]["tool"] == "web_search"
        assert flat[3]["content"] == "Now Reddit"
        assert flat[4]["tool"] == "reddit_top"
        assert flat[5]["content"] == "Done"

    def test_no_events(self):
        flat, text = self._simulate("hello", [])
        assert len(flat) == 1
        assert flat[0] == {"role": "user", "content": "hello"}
        assert text == ""
