#!/usr/bin/env python3
"""Antigravity & Cursor 原生插件官方规范校验器(CI + 本地通用)。

校验内容:
  1. Antigravity (.antigravity-plugin/plugin.json, rules/AGENTS.md, hooks.json,
     assets/logo.svg, skills/*/SKILL.md) — 严格对照
     https://antigravity.google/schemas/v1/plugin.json (additionalProperties: false)
  2. Cursor (.cursor-plugin/plugin.json, .cursor-plugin/marketplace.json,
     .cursor-plugin/rules/drogon-plugin.mdc) — 严格对照
     https://cursor.com/docs/reference/plugins
  3. 若当前环境安装了 Antigravity CLI (`agy`),自动追加运行
     `agy plugin validate --json .` 并按官方文档过滤已知多工具仓库预期告警。
"""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent

KEBAB_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
ANTIGRAVITY_ALLOWED_KEYS = frozenset({
    "$schema", "name", "displayName", "description", "version", "disabled",
    "logo", "suggestedPrompts", "skills", "author", "homepage", "repository",
    "license", "keywords", "extensions",
})
CURSOR_PLUGIN_ALLOWED_KEYS = frozenset({
    "$schema", "name", "description", "version", "author", "homepage",
    "repository", "license", "keywords", "logo", "rules", "agents", "skills",
    "commands", "hooks", "mcpServers", "variables", "extensions",
})
CURSOR_MP_ENTRY_ALLOWED_KEYS = frozenset({
    "name", "source", "description", "minClientVersions",
})
# 官方多工具仓库白名单(https://antigravity.google/docs/build-plugins/#recommendations-for-ci)
MULTITOOL_IGNORED_FILES = frozenset({
    ".mcp.json", "mcp.json", "AGENTS.md", "GEMINI.md", "CLAUDE.md",
    "hooks/hooks.json", "gemini-extension.json",
})


def validate_antigravity() -> "list[str]":
    problems = []
    p = REPO / ".antigravity-plugin" / "plugin.json"
    if not p.is_file():
        return ["缺失 .antigravity-plugin/plugin.json"]
    data = json.loads(p.read_text(encoding="utf-8"))

    extra = sorted(set(data.keys()) - ANTIGRAVITY_ALLOWED_KEYS)
    if extra:
        problems.append(f".antigravity-plugin/plugin.json 含未允许字段(additionalProperties:false): {extra}")
    if not KEBAB_RE.match(str(data.get("name", ""))):
        problems.append(f".antigravity-plugin/plugin.json name 非法: {data.get('name')!r}")
    display = str(data.get("displayName", ""))
    for forbidden_prefix in ("Antigravity", "Gemini", "Claude", "Cursor"):
        if display.startswith(forbidden_prefix):
            problems.append(f".antigravity-plugin/plugin.json displayName 不得以 {forbidden_prefix} 开头")
    prompts = data.get("suggestedPrompts", [])
    if not isinstance(prompts, list) or len(prompts) > 3:
        problems.append(".antigravity-plugin/plugin.json suggestedPrompts 须为最多 3 项数组")
    logo = data.get("logo")
    if logo:
        logo_path = REPO / logo
        if not logo_path.is_file():
            problems.append(f".antigravity-plugin/plugin.json logo 文件不存在: {logo}")

    if not (REPO / "rules" / "AGENTS.md").is_file():
        problems.append("缺失 rules/AGENTS.md(Antigravity 原生插件规则)")

    hooks_p = REPO / "hooks.json"
    if not hooks_p.is_file():
        problems.append("缺失 hooks.json(Antigravity 原生插件钩子)")
    else:
        hdata = json.loads(hooks_p.read_text(encoding="utf-8"))
        if not isinstance(hdata, dict) or not hdata:
            problems.append("hooks.json 须为非空命名钩子组对象")
        for group_name, group in hdata.items():
            if not isinstance(group, dict):
                problems.append(f"hooks.json[{group_name}] 须为对象")
                continue
            for ev in ("PreToolUse", "PostToolUse"):
                for entry in group.get(ev, []):
                    for h in entry.get("hooks", []):
                        cmd = h.get("command", "")
                        if "${PLUGIN_ROOT}" in cmd:
                            problems.append(f"hooks.json[{group_name}].{ev} 不得使用 ${{PLUGIN_ROOT}},须用相对路径")

    return problems


def validate_cursor() -> "list[str]":
    problems = []
    cp = REPO / ".cursor-plugin" / "plugin.json"
    cm = REPO / ".cursor-plugin" / "marketplace.json"
    if not cp.is_file():
        return ["缺失 .cursor-plugin/plugin.json"]
    if not cm.is_file():
        return ["缺失 .cursor-plugin/marketplace.json"]

    pdata = json.loads(cp.read_text(encoding="utf-8"))
    extra = sorted(set(pdata.keys()) - CURSOR_PLUGIN_ALLOWED_KEYS)
    if extra:
        problems.append(f".cursor-plugin/plugin.json 含未识别字段: {extra}")
    if not KEBAB_RE.match(str(pdata.get("name", ""))):
        problems.append(f".cursor-plugin/plugin.json name 非法: {pdata.get('name')!r}")
    for key in ("skills", "rules", "logo"):
        val = pdata.get(key)
        if isinstance(val, str):
            if val.startswith("/") or ".." in Path(val).parts:
                problems.append(f".cursor-plugin/plugin.json {key} 必须为安全相对路径: {val}")
            elif not (REPO / val).exists():
                problems.append(f".cursor-plugin/plugin.json {key} 目标不存在: {val}")

    mdata = json.loads(cm.read_text(encoding="utf-8"))
    if not mdata.get("name") or not isinstance(mdata.get("owner"), dict) or not mdata["owner"].get("name"):
        problems.append(".cursor-plugin/marketplace.json 缺少必填 name 或 owner.name")
    for idx, entry in enumerate(mdata.get("plugins", [])):
        extra_e = sorted(set(entry.keys()) - CURSOR_MP_ENTRY_ALLOWED_KEYS)
        if extra_e:
            problems.append(f".cursor-plugin/marketplace.json plugins[{idx}] 含非法扩展字段: {extra_e}")
        src = entry.get("source", "")
        if isinstance(src, str) and (src.startswith("/") or ".." in Path(src).parts):
            problems.append(f".cursor-plugin/marketplace.json plugins[{idx}].source 路径非法: {src}")

    mdc = REPO / ".cursor-plugin" / "rules" / "drogon-plugin.mdc"
    if not mdc.is_file():
        problems.append("缺失 .cursor-plugin/rules/drogon-plugin.mdc")
    else:
        txt = mdc.read_text(encoding="utf-8")
        if not txt.startswith("---\n") or "alwaysApply: true" not in txt.split("---", 2)[1]:
            problems.append(".cursor-plugin/rules/drogon-plugin.mdc 缺少标准 YAML frontmatter(alwaysApply: true)")
    return problems


def validate_agy_cli_if_present() -> "list[str]":
    agy = shutil.which("agy")
    if not agy:
        return []
    r = subprocess.run(
        [agy, "plugin", "validate", "--json", str(REPO)],
        capture_output=True, text=True, encoding="utf-8",
    )
    try:
        report = json.loads(r.stdout)
    except json.JSONDecodeError:
        return [f"agy plugin validate 返回非 JSON (rc={r.returncode}): {r.stderr.strip()}"]
    manifest = report.get("manifest", "")
    problems = []
    for f in report.get("findings", []):
        sev = f.get("severity")
        fpath = f.get("file", "")
        if sev == "error":
            problems.append(f"[agy error] {fpath}: {f.get('message')}")
        elif sev == "warning":
            if fpath in MULTITOOL_IGNORED_FILES:
                continue
            if fpath == "plugin.json" and manifest != "plugin.json":
                continue
            problems.append(f"[agy warning] {fpath}: {f.get('message')}")
    return problems


def main() -> int:
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass

    problems = []
    problems.extend(validate_antigravity())
    problems.extend(validate_cursor())
    problems.extend(validate_agy_cli_if_present())

    if problems:
        print("❌ 插件规范校验未通过:")
        for p in problems:
            print("  -", p)
        return 1
    print("✅ Antigravity 与 Cursor 原生插件官方规范校验通过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
