#!/usr/bin/env python3
"""Test all LLM tools via the chat API.

Usage:
  python scripts/test_all_tools.py                    # uses default testuser
  python scripts/test_all_tools.py --username foo --password bar
  python scripts/test_all_tools.py --url http://localhost:8000
"""

import argparse
import json
import sys
import time
import requests

BASE = "http://localhost:8000"


def login_or_register(url, username, password):
    """Try to login, register if that fails."""
    resp = requests.post(f"{url}/api/login", json={"username": username, "password": password})
    if resp.status_code == 200:
        return resp.json()["token"]
    resp = requests.post(f"{url}/api/register", json={"username": username, "password": password})
    if resp.status_code == 200:
        return resp.json()["token"]
    raise RuntimeError(f"Auth failed: {resp.text[:200]}")


def send(url, token, msg, model="openrouter/owl-alpha"):
    """Send a message and stream the response. Returns (text, tools_called)."""
    resp = requests.post(
        f"{url}/api/chat",
        headers={"Authorization": f"Bearer {token}"},
        json={"messages": [{"role": "user", "content": msg}], "model": model},
        stream=True,
        timeout=180,
    )
    text = ""
    tools_called = []
    for line in resp.iter_lines():
        if not line or line == b"data: [DONE]":
            continue
        if line.startswith(b"data: "):
            try:
                data = json.loads(line[6:])
                t = data.get("type", "")
                if t == "text-delta":
                    text += data["delta"]
                elif t == "tool-input-start":
                    name = data.get("toolName") or data.get("name") or data.get("tool", "?")
                    inp = data.get("input", "")
                    if name and name not in [t[0] for t in tools_called]:
                        tools_called.append((name, inp))
                elif t == "tool-input-available" and tools_called and not tools_called[-1][1]:
                    inp = data.get("input", "")
                    if inp:
                        tools_called[-1] = (tools_called[-1][0], inp)
            except json.JSONDecodeError:
                pass
    return text, tools_called


GREEN = "\033[92m"
RED = "\033[91m"
YELLOW = "\033[93m"
RESET = "\033[0m"


def ok(msg=""):
    return f"{GREEN}✓{RESET} {msg}"


def fail(msg=""):
    return f"{RED}✗{RESET} {msg}"


def warn(msg=""):
    return f"{YELLOW}⚠{RESET} {msg}"


TESTS = [
    ("1. Greeting", "Hi! What tools do you have available?", None),
    ("2. Reddit Top", "What are the top posts on wallstreetbets right now?",
     lambda t, tc: any("reddit" in tn.lower() for tn, _ in tc)),
    ("3. Web Search", "Search the web for latest news about Apple stock",
     lambda t, tc: any("web_search" in tn for tn, _ in tc)),
    ("4. Reddit Search", "Search Reddit for discussions about AI stocks",
     lambda t, tc: any("reddit_search" in tn for tn, _ in tc)),
    ("5. LinkedIn Jobs", "Can you search LinkedIn for Frontend Developer jobs?",
     lambda t, tc: any("linkedin" in tn.lower() for tn, _ in tc)),
    ("6. Multi-Reddit", "What's hot on stocks and investing subreddits right now?",
     lambda t, tc: any("multi_reddit" in tn for tn, _ in tc)),
    ("7. Fact Check", "Fact check: Is Apple's market cap over 3 trillion?",
     lambda t, tc: any("fact_check" in tn for tn, _ in tc)),
    ("8. Fetch Article", "Get the full content of https://example.com",
     lambda t, tc: any("fetch_article" in tn for tn, _ in tc) or len(t) > 50),
    ("9. Report (quick)", "Give me a quick report on Nvidia based on Reddit",
     lambda t, tc: len(t) > 200),
    ("10. Bash (date)", "What's the current date and time?",
     lambda t, tc: "202" in t),
]


def main():
    p = argparse.ArgumentParser(description="Test all LLM tools via chat API")
    p.add_argument("--url", default=BASE, help="API base URL")
    p.add_argument("--username", default="testuser", help="Login username")
    p.add_argument("--password", default="testpass123", help="Login password")
    args = p.parse_args()

    print("=" * 60)
    print(f"  Tool Test Suite — {len(TESTS)} tests")
    print(f"  API: {args.url}")
    print("=" * 60)

    token = login_or_register(args.url, args.username, args.password)
    print(f"  Authenticated: {ok()}\n")

    passed = 0
    failed = 0

    for name, msg, checker in TESTS:
        print(f"  {name}")
        print(f"    └─ {msg[:60]}{'...' if len(msg) > 60 else ''}")
        sys.stdout.flush()

        try:
            text, tools = send(args.url, token, msg)
        except Exception as e:
            print(f"    └─ {fail(f'Exception: {e}')}\n")
            failed += 1
            continue

        tool_names = [tn for tn, _ in tools]
        tool_summary = ", ".join(tool_names) if tool_names else "(none)"

        if checker:
            result = checker(text, tools)
            if result:
                print(f"    └─ {ok(f'{tool_summary}')}")
                passed += 1
            else:
                print(f"    └─ {fail(f'{tool_summary}')}")
                print(f"       Text length: {len(text)}")
                failed += 1
        else:
            print(f"    └─ {ok(f'replied, tools: {tool_summary}')}")
            passed += 1

        time.sleep(1)

    print("\n" + "=" * 60)
    total = passed + failed
    if failed == 0:
        print(f"  {ok()} {passed}/{total} passed")
    else:
        print(f"  {fail()} {passed}/{total} passed, {failed} failed")
    print("=" * 60)
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
