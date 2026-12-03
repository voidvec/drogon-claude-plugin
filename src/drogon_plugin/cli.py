#!/usr/bin/env python3
"""drogon-claude-plugin — 多宿主 CLI 入口(PyPI 参考实现)。

模块化结构:
  · hosts.py     — 宿主注册表、互斥规则、官方规则模板渲染与启用指引
  · fs_ops.py    — 路径安全护栏、资产复制/哈希、陈旧备份回收、三态指令文件与安装戳
  · installer.py — install / verify / upgrade / uninstall 核心流程与回滚
  · scanner.py   — scan 独立 API 违规扫描器
  · cli.py       — 参数解析与向后兼容符号导出
"""

import argparse
import json
import os  # noqa: F401 (re-exported for test monkeypatching)
import sys

from .fs_ops import (  # noqa: F401
    _bundled_skill_count,
    _copy_assets,
    _remove_legacy_layout,
    _skills_ok,
    _version,
)
from .hosts import ALL_HOSTS, HOSTS, _HOST_HINTS  # noqa: F401
from .installer import (  # noqa: F401
    _host_artifact_ok,
    cmd_install,
    cmd_uninstall,
    cmd_upgrade,
    cmd_verify,
    uninstall_component_kinds,
)
from .scanner import cmd_scan


def cmd_hosts(args) -> int:
    print("支持的宿主(all 为默认互斥集合;opt-in 宿主可经 --host 显式指定):")
    for h, conf in HOSTS.items():
        in_all = "✅ all   " if h in ALL_HOSTS else "   opt-in"
        print(f"  {h:15s}{in_all}  {conf['kind']}")
    return 0


def cmd_version(args) -> int:
    try:
        from . import PLUGIN_VERSION
    except ImportError:
        PLUGIN_VERSION = "?"
    print(f"drogon-claude-plugin (pypi) v{_version()} | 内置插件 v{PLUGIN_VERSION}")
    return 0


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="drogon-claude-plugin",
        description="Drogon C++ 多宿主编程 Agent 插件安装器(支持 Antigravity / Claude Code / Codex / Cursor / Windsurf / Copilot / Cline / OpenCode / Kiro / Gemini 等)。",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("install", help="安装插件产物(默认全部互斥宿主)")
    p.add_argument("--target", help="项目根目录(默认当前目录)")
    p.add_argument("--host", help="宿主列表(逗号分隔;默认 all)")
    p.add_argument(
        "--force-agents",
        action="store_true",
        help="项目已有 AGENTS.md/GEMINI.md/CODEBUDDY.md 时追加标记段(默认跳过不动)",
    )
    p.set_defaults(func=cmd_install)

    p = sub.add_parser("verify", help="校验已安装产物")
    p.add_argument("--target")
    p.set_defaults(func=cmd_verify)

    p = sub.add_parser("upgrade", help="升级到随包版本(默认范围 = 已安装宿主)")
    p.add_argument("--target")
    p.add_argument("--host", help="只升级指定宿主(默认:安装戳中已安装的宿主)")
    p.add_argument(
        "--force-agents",
        action="store_true",
        help="用户已有 AGENTS.md/GEMINI.md/CODEBUDDY.md 时追加标记段(默认跳过不动)",
    )
    p.set_defaults(func=cmd_upgrade)

    p = sub.add_parser(
        "uninstall",
        help="移除插件产物",
        epilog=(
            "粒度说明:claude/zcode 共用 .drogon-plugin/ bundle,按宿主粒度无法拆分,"
            "卸载任一 bundle 宿主即移除整个 bundle;其它宿主只移除各自的落点。"
        ),
    )
    p.add_argument("--target")
    p.add_argument("--host", help="只移除指定宿主的产物(默认全部)")
    p.set_defaults(func=cmd_uninstall)

    p = sub.add_parser("scan", help="扫描 drogon API 违规(无钩子宿主 / CI)")
    p.add_argument("--target")
    p.add_argument("--format", choices=["human", "json"], default="human")
    p.add_argument("--strict", action="store_true", help="发现违规时退出码 1(CI 拦截)")
    p.add_argument("paths", nargs="*", help="扫描路径(默认整个项目)")
    p.set_defaults(func=cmd_scan)

    sub.add_parser("hosts", help="列出支持的宿主").set_defaults(func=cmd_hosts)
    sub.add_parser("version", help="显示版本").set_defaults(func=cmd_version)
    return parser


def available_commands() -> "list[str]":
    parser = _build_parser()
    for action in parser._actions:
        if isinstance(action, argparse._SubParsersAction):
            return sorted(action.choices.keys())
    return []


def _utf8_stdio() -> None:
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass


def main(argv: "list[str] | None" = None) -> int:
    _utf8_stdio()
    parser = _build_parser()
    args = parser.parse_args(argv)

    try:
        return args.func(args)
    except KeyboardInterrupt:
        return 130
    except (OSError, json.JSONDecodeError) as e:
        print(f"❌ {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
