#!/usr/bin/env python3
"""Antigravity native PreToolUse hook for drogon-claude-plugin.

Reads Antigravity's camelCase JSON hook payload on stdin for write_file/edit_file,
reuses hooks/posttooluse.py's rule engine to detect Drogon API violations, and
returns {"decision": "deny", "reason": ...} on error-severity violations or
{"decision": "allow"} otherwise.

Fail-open contract: any malformed payload or unexpected exception returns
{"decision": "allow"} with exit code 0 so the host agent is never broken.
"""
import importlib.util
import json
import os
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


def _utf8_stdio() -> None:
    for s in (sys.stdin, sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass


def _load_scanner():
    sys.dont_write_bytecode = True
    scanner_path = REPO_ROOT / "hooks" / "posttooluse.py"
    spec = importlib.util.spec_from_file_location("drogon_posttooluse_ag", scanner_path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def evaluate(payload: dict, scanner) -> dict:
    """Evaluate an Antigravity PreToolUse payload -> decision dict."""
    if not isinstance(payload, dict):
        return {"decision": "allow"}

    tool_call = payload.get("toolCall")
    if not isinstance(tool_call, dict):
        return {"decision": "allow"}

    tool_name = tool_call.get("name", "")
    if tool_name not in ("write_file", "edit_file"):
        return {"decision": "allow"}

    args = tool_call.get("args")
    if not isinstance(args, dict):
        return {"decision": "allow"}

    file_path = args.get("Path") or args.get("path") or ""
    if not isinstance(file_path, str) or not file_path:
        return {"decision": "allow"}

    category = scanner.file_category(file_path)
    if category is None:
        return {"decision": "allow"}

    new_text = args.get("Content") if tool_name == "write_file" else args.get("Replacement")
    if not isinstance(new_text, str) or not new_text:
        return {"decision": "allow"}

    hits = scanner.scan_text(new_text, scanner.rules_for(category))
    errors = [r for r in hits if r.severity == "error"]
    if not errors:
        return {"decision": "allow"}

    lines = [
        f"Drogon API violation(s) blocked in `{os.path.basename(file_path)}`:",
        *[f"- [{r.rule_id}] {r.message} (see skill `{r.guide}`)" for r in errors],
        "Fix the violation(s) above and retry the file edit.",
    ]
    return {"decision": "deny", "reason": "\n".join(lines)}


def main() -> int:
    _utf8_stdio()
    try:
        payload = json.load(sys.stdin)
    except (ValueError, IOError):
        print(json.dumps({"decision": "allow"}))
        return 0

    try:
        scanner = _load_scanner()
        result = evaluate(payload, scanner)
    except Exception:
        result = {"decision": "allow"}

    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
