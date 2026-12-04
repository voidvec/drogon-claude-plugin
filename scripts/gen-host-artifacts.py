#!/usr/bin/env python3
"""宿主产物生成器 — 从单一事实源生成各 coding agent 宿主的接入产物.

事实源:skills/(技能数量由目录实枚举)+ CLAUDE.md(规则层)+ VERSION(版本单一来源)。

生成(仓库内、随 git 提交):
  AGENTS.md                        通用规则文件(CLAUDE.md 去宿主专有内容)
  GEMINI.md                        Gemini CLI 扩展上下文(内容同 AGENTS.md)
  gemini-extension.json            Gemini CLI 扩展清单(skills/ 自动发现)
  .codex-plugin/plugin.json        Codex 插件清单
  .agents/plugins/marketplace.json Codex 原生 marketplace(policy 三件套必填)

版本同步(改写既有文件的 version 字段):
  .claude-plugin/plugin.json / .zcode-plugin/plugin.json /
  .claude-plugin/marketplace.json / pyproject.toml / npm/package.json /
  src/drogon_plugin/__init__.py(__version__ 与 PLUGIN_VERSION)

用法:
  python scripts/gen-host-artifacts.py           生成/同步
  python scripts/gen-host-artifacts.py --check   只校验是否最新(CI 用)

注意:.agents/ 只服务 Codex 对本仓库的发现,**不进入** sync-assets 发行资产
(不能被 CLI 装进用户项目)。
"""
import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
VERSION_FILE = REPO / "VERSION"
RULES_SOURCE = REPO / "docs" / "RULES.source.md"

REPO_URL = "https://github.com/voidvec/drogon-skills"
DESCRIPTION = (
    "Drogon C++ 后端开发规则与技能: 基于 Drogon 框架编写正确的异步代码, "
    "避开回调/事件循环等高频陷阱。适用于 Claude Code、ZCode、Codex、Cursor、"
    "VS Code (Copilot)、Gemini CLI 等 coding agent。"
)
DESCRIPTION_EN = (
    "Drogon C++ backend rules & skills: correct async code, avoiding "
    "callback / event-loop pitfalls. Works with Claude Code, ZCode, Codex, "
    "Cursor, VS Code (Copilot), Gemini CLI and any AGENTS.md-compatible agent."
)
KEYWORDS = ["drogon", "cpp", "c++", "web-framework", "async", "http-server", "orm", "backend"]

GENERATED_HEADER_NOTE = (
    "> 本文件由 drogon-skills v{v} 自动生成,请勿手改(源:CLAUDE.md;"
    "重新生成:python scripts/gen-host-artifacts.py)。适用于任何读取 AGENTS.md "
    "的 coding agent。"
)


def read_version() -> str:
    return VERSION_FILE.read_text(encoding="utf-8").strip()


def skill_count() -> int:
    """技能数量单一事实源:实枚举 skills/ 目录(禁止在任何产物里硬编码数字)。"""
    d = REPO / "skills"
    return len([p for p in d.iterdir() if p.is_dir()]) if d.is_dir() else 0


# ---------------------------------------------------------------------------
# AGENTS.md / GEMINI.md:CLAUDE.md → 宿主中立规则文件
# ---------------------------------------------------------------------------


def build_agents_md(claude_md: str, version: str) -> str:
    """CLAUDE.md 去宿主专有内容:剥离标题与引言块、剥离「安装 / 升级」节。"""
    # 1) 去掉尾部宿主专有的安装/升级章节
    body = claude_md.split("\n## 安装 / 升级\n")[0].rstrip()
    # 2) 剥离原标题行与其后的 blockquote 引言
    lines = body.split("\n")
    i = 1 if lines and lines[0].startswith("# ") else 0
    while i < len(lines) and (lines[i].startswith(">") or lines[i].strip() == ""):
        i += 1
    content = "\n".join(lines[i:]).lstrip("\n")

    header = "# Drogon 后端开发规则\n\n"
    note = GENERATED_HEADER_NOTE.format(v=version) + "\n"
    skills_note = (
        f">\n> 下文的 Skill 路由表指向随插件分发的 {skill_count()} 个技能"
        "(Claude Code / ZCode / Codex / Cursor / VS Code / Gemini CLI 经各自机制安装后可用)。"
        "若当前环境只落了规则文件,路由表仍可作为 drogon 领域地图使用。\n"
    )
    return header + note + skills_note + "\n" + content + "\n"




CLAUDE_INSTALL_FOOTER = """## 安装 / 升级

- **Claude Code**：`claude plugin marketplace add https://github.com/voidvec/drogon-skills` → `claude plugin install drogon` → 升级 `claude plugin update drogon`。
- **ZCode**：在插件管理中添加同一 marketplace（GitHub 源）后安装 `drogon`。
- **CLI 安装器**（PyPI 主维护 / npm 兼容，`drogon-skills` 命令）：`install` / `verify` / `upgrade` / `uninstall`，资产装入项目 `.drogon-plugin/`，不触碰项目自有文件。
"""


def _strip_rule_header(md_text: str) -> str:
    body = md_text.split("\n## 安装 / 升级\n")[0].rstrip()
    lines = body.split("\n")
    i = 1 if lines and lines[0].startswith("# ") else 0
    while i < len(lines) and (lines[i].startswith(">") or lines[i].strip() == ""):
        i += 1
    return "\n".join(lines[i:]).lstrip("\n")


def build_claude_md(rules_source: str, version: str) -> str:
    """从宿主中立的 docs/RULES.source.md 派生 CLAUDE.md(含 Claude/ZCode 导语与安装节)。"""
    content = _strip_rule_header(rules_source)
    header = (
        "# Drogon 后端开发规则\n\n"
        f"> 本文件由 `drogon` 插件 v{version} 自动生成（源：`docs/RULES.source.md`；"
        "重新生成：`python scripts/gen-host-artifacts.py`），规则适用于所有受支持宿主（Claude Code、ZCode、Codex、Cursor、VS Code、Gemini CLI 等）。规则针对 drogon v1.9.13。\n"
        ">\n"
        "> **本文只列顶层纪律（跨所有任务的高频陷阱）+ Skill 路由表**。具体模板、API 速查、配置格式等详细知识已下沉到各 Skill 的 "
        "`references/code-guide.md`，按需加载——遇到对应任务时**主动调用对应 Skill**，不要凭记忆写代码。\n\n"
    )
    return header + content + "\n\n" + CLAUDE_INSTALL_FOOTER


# ---------------------------------------------------------------------------
# JSON 产物
# ---------------------------------------------------------------------------


def build_codex_plugin_json(version: str) -> str:
    data = {
        "name": "drogon",
        "version": version,
        "description": DESCRIPTION,
        "author": {"name": "voidvec"},
        "homepage": REPO_URL + "#readme",
        "repository": REPO_URL,
        "license": "MIT",
        "keywords": KEYWORDS,
        "skills": "./skills/",
        # hooks 位于默认路径 hooks/hooks.json,Codex 会自动发现;显式声明以自文档化
        "hooks": "./hooks/hooks.json",
        "interface": {
            "displayName": "Drogon C++ Backend",
            "shortDescription": (
                "Drogon C++ 后端开发规则与技能"
                f"(异步回调/事件循环纪律 + {skill_count()} 个代码生成技能)"
            ),
            "category": "Software development",
        },
    }
    return json.dumps(data, ensure_ascii=False, indent=2) + "\n"


def build_codex_marketplace_json(version: str) -> str:
    data = {
        "name": "drogon-claude-plugin",
        "interface": {"displayName": "drogon-claude-plugin"},
        "plugins": [
            {
                "name": "drogon",
                # 本仓库即插件根(skills/ hooks/ .codex-plugin/ 都在根)
                "source": {"source": "local", "path": "./"},
                # Codex marketplace 条目必填三件套(developers.openai.com/codex/plugins/build)
                "policy": {"installation": "AVAILABLE", "authentication": "ON_INSTALL"},
                "category": "Software development",
                "version": version,
                "description": DESCRIPTION,
            }
        ],
    }
    return json.dumps(data, ensure_ascii=False, indent=2) + "\n"


def build_gemini_extension_json(version: str) -> str:
    data = {
        "name": "drogon",
        "version": version,
        "description": DESCRIPTION_EN,
        # Gemini CLI:启用 skills/ 自动发现 + GEMINI.md 每会话上下文注入
        "contextFileName": "GEMINI.md",
    }
    return json.dumps(data, ensure_ascii=False, indent=2) + "\n"




def build_antigravity_plugin_json(version: str) -> str:
    """Antigravity 原生插件清单(.antigravity-plugin/plugin.json)。

    遵循 https://antigravity.google/schemas/v1/plugin.json (additionalProperties: false)。
    同时适用于 Antigravity CLI (`agy plugin install`) 与 Antigravity App (跨端同步)。
    """
    data = {
        "$schema": "https://antigravity.google/schemas/v1/plugin.json",
        "name": "drogon",
        "displayName": "Drogon C++ Backend",
        "version": version,
        "logo": "assets/logo.svg",
        "description": (
            f"Drogon C++ backend rules, {skill_count()} code-generation skills, and API-violation "
            "hooks for correct async callback, coroutine, and event-loop code."
        ),
        "suggestedPrompts": [
            "Create a Drogon async HttpController with coroutine handler and JSON response",
            "Generate Drogon PostgreSQL db_clients config and async ORM CRUD repository",
            "Review my Drogon C++ handlers, CSP views, and config files for async or API pitfalls",
        ],
        "author": {"name": "voidvec", "url": "https://github.com/voidvec"},
        "homepage": REPO_URL + "#readme",
        "repository": REPO_URL,
        "license": "MIT",
        "keywords": KEYWORDS,
    }
    return json.dumps(data, ensure_ascii=False, indent=2) + "\n"


def build_antigravity_hooks_json() -> str:
    """Antigravity 原生插件生命周期钩子(hooks.json)。

    遵循 https://antigravity.google/docs/build-plugins/#lifecycle-hooks:
    顶层为命名钩子组,相对路径以 <plugin-root> 为工作目录。
    """
    data = {
        "drogon-guard": {
            "enabled": True,
            "PreToolUse": [
                {
                    "matcher": "write_file|edit_file",
                    "hooks": [
                        {
                            "type": "command",
                            "command": "python3 ./scripts/antigravity-hook.py",
                            "timeout": 10,
                        }
                    ],
                }
            ],
        }
    }
    return json.dumps(data, ensure_ascii=False, indent=2) + "\n"




def build_cursor_plugin_json(version: str) -> str:
    """Cursor 原生插件清单(.cursor-plugin/plugin.json)。

    遵循 https://cursor.com/docs/reference/plugins:
    显式指向 ./skills/ 与 ./.cursor-plugin/rules(与 Antigravity 的 rules/AGENTS.md 隔离,零冲突)。
    """
    data = {
        "name": "drogon",
        "version": version,
        "description": DESCRIPTION_EN,
        "author": {"name": "voidvec"},
        "homepage": REPO_URL + "#readme",
        "repository": REPO_URL,
        "license": "MIT",
        "keywords": KEYWORDS,
        "logo": "assets/logo.svg",
        "skills": "./skills/",
        "rules": "./.cursor-plugin/rules",
    }
    return json.dumps(data, ensure_ascii=False, indent=2) + "\n"


def build_cursor_marketplace_json(version: str) -> str:
    """Cursor 原生 marketplace 清单(.cursor-plugin/marketplace.json)。

    遵循 https://cursor.com/docs/reference/plugins 及 cursor/plugins#281:
    插件条目严格使用精简白名单字段(name / source / description),keywords 等归属 plugin.json。
    """
    data = {
        "name": "drogon-claude-plugin",
        "owner": {"name": "voidvec"},
        "metadata": {
            "description": DESCRIPTION_EN,
            "version": version,
        },
        "plugins": [
            {
                "name": "drogon",
                "source": "./",
                "description": DESCRIPTION_EN,
            }
        ],
    }
    return json.dumps(data, ensure_ascii=False, indent=2) + "\n"


def build_cursor_rule_mdc(agents_md: str) -> str:
    """Cursor 原生插件规则文件(.cursor-plugin/rules/drogon-plugin.mdc)。"""
    return (
        "---\n"
        "description: Drogon C++ 后端开发规则(异步回调/事件循环纪律 + Skill 路由)\n"
        "alwaysApply: true\n"
        "---\n\n"
        + agents_md
    )


# ---------------------------------------------------------------------------
# 既有文件版本同步
# ---------------------------------------------------------------------------

SYNC_RULES = (
    # (path, kind)  kind: json-field | py-assign | toml-version
    (".claude-plugin/plugin.json", "json-field:version"),
    (".zcode-plugin/plugin.json", "json-field:version"),
    (".claude-plugin/marketplace.json", "json-field:plugins[0].version"),
    ("pyproject.toml", "toml-version"),
    ("npm/package.json", "json-field:version"),
    ("src/drogon_plugin/__init__.py", "py-assign:__version__"),
    ("src/drogon_plugin/__init__.py", "py-assign:PLUGIN_VERSION"),
)


def _sync_json_field(text: str, field: str, version: str) -> str:
    if field == "version":
        return re.sub(
            r'("version"\s*:\s*")[^"]+(")', r"\g<1>" + version + r"\g<2>", text, count=1
        )
    if field == "plugins[0].version":
        return re.sub(
            r'("plugins"\s*:\s*\[[\s\S]*?"version"\s*:\s*")[^"]+(")',
            r"\g<1>" + version + r"\g<2>",
            text,
            count=1,
        )
    raise ValueError(field)


def sync_file(path: Path, kind: str, version: str) -> bool:
    """按规则改写文件中的版本;返回是否有变化。"""
    text = path.read_text(encoding="utf-8")
    new = text
    if kind.startswith("json-field:"):
        new = _sync_json_field(text, kind.split(":", 1)[1], version)
    elif kind == "toml-version":
        new = re.sub(
            r'(^version\s*=\s*")[^"]+(")', r"\g<1>" + version + r"\g<2>", text, count=1, flags=re.M
        )
    elif kind.startswith("py-assign:"):
        name = kind.split(":", 1)[1]
        new = re.sub(
            rf'(^{name}\s*=\s*")[^"]+(")', r"\g<1>" + version + r"\g<2>", text, count=1, flags=re.M
        )
    else:
        raise ValueError(kind)
    if new != text:
        _write_lf(path, new)
        return True
    return False


# ---------------------------------------------------------------------------
# 主流程
# ---------------------------------------------------------------------------


def _read_raw(path: Path) -> str:
    """按原始字节读文本,关闭换行翻译。

    默认文本模式会把文件里的 CRLF 读成 LF,于是 F13 那类污染在比对时永远是
    "old == content" 的假象,陈旧文件再也改不掉,--check 也看不见。
    """
    with path.open("r", encoding="utf-8", newline="") as fh:
        return fh.read()


def _write_lf(path: Path, text: str) -> None:
    """显式按 LF 写出。

    回归(第四轮批次③ F13):默认文本模式在 Windows 会把 "\n" 翻译成 "\r\n"
    (newline=None 的平台默认),本机生成一次宿主产物就污染整文件 ——
    sync-assets.py 用 copy2 原样搬运字节,不带 git 的 clean 过滤器,所以 CRLF
    会一路带进 `npm/assets/`、`drogon_plugin_assets/`,连本地构建的 wheel 都
    受影响(发布走 ubuntu CI 重生成所以线上无恙,但诊断仍应修根因)。

    用 open(newline=) 而非 write_text(newline=):后者是 3.10+ 的 Path 参数,
    本仓库最低支持 3.9(CI 矩阵),3.11 上 publish 流程也会因此崩。
    """
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)


def generate(version: str) -> list:
    written = []
    rules_source = RULES_SOURCE.read_text(encoding="utf-8")
    agents_md = build_agents_md(rules_source, version)
    claude_md = build_claude_md(rules_source, version)

    outputs = {
        "CLAUDE.md": claude_md,
        "AGENTS.md": agents_md,
        "GEMINI.md": agents_md,
        "gemini-extension.json": build_gemini_extension_json(version),
        ".codex-plugin/plugin.json": build_codex_plugin_json(version),
        ".agents/plugins/marketplace.json": build_codex_marketplace_json(version),
        ".antigravity-plugin/plugin.json": build_antigravity_plugin_json(version),
        "rules/AGENTS.md": agents_md,
        "hooks.json": build_antigravity_hooks_json(),
        ".cursor-plugin/plugin.json": build_cursor_plugin_json(version),
        ".cursor-plugin/marketplace.json": build_cursor_marketplace_json(version),
        ".cursor-plugin/rules/drogon-plugin.mdc": build_cursor_rule_mdc(agents_md),
    }
    for rel, content in outputs.items():
        p = REPO / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        # 按原始字节读:被 F13 写坏的 CRLF 只有在不过滤时才暴露出来,
        # 进而被下面的 _write_lf 自愈。
        old = _read_raw(p) if p.is_file() else None
        if old != content:
            _write_lf(p, content)
            written.append(rel)

    for rel, kind in SYNC_RULES:
        if sync_file(REPO / rel, kind, version):
            written.append(rel)
    return written


def check(version: str) -> list:
    """返回不一致项列表(空 = 全部最新)。"""
    problems = []
    rules_source = RULES_SOURCE.read_text(encoding="utf-8")
    agents_md = build_agents_md(rules_source, version)
    claude_md = build_claude_md(rules_source, version)
    expect = {
        "CLAUDE.md": claude_md,
        "AGENTS.md": agents_md,
        "GEMINI.md": agents_md,
        "gemini-extension.json": build_gemini_extension_json(version),
        ".codex-plugin/plugin.json": build_codex_plugin_json(version),
        ".agents/plugins/marketplace.json": build_codex_marketplace_json(version),
        ".antigravity-plugin/plugin.json": build_antigravity_plugin_json(version),
        "rules/AGENTS.md": agents_md,
        "hooks.json": build_antigravity_hooks_json(),
        ".cursor-plugin/plugin.json": build_cursor_plugin_json(version),
        ".cursor-plugin/marketplace.json": build_cursor_marketplace_json(version),
        ".cursor-plugin/rules/drogon-plugin.mdc": build_cursor_rule_mdc(agents_md),
    }
    for rel, content in expect.items():
        p = REPO / rel
        if not p.is_file():
            problems.append(f"缺失 {rel}")
        elif _read_raw(p) != content:
            # 同 generate():默认文本模式会抹平 CRLF,"--check" 门禁看不见、长期假绿。
            problems.append(f"{rel} 与事实源不一致")

    for rel, kind in SYNC_RULES:
        text = (REPO / rel).read_text(encoding="utf-8")
        if kind == "json-field:version":
            m = re.search(r'"version"\s*:\s*"([^"]+)"', text)
        elif kind == "json-field:plugins[0].version":
            m = re.search(r'"plugins"\s*:\s*\[[\s\S]*?"version"\s*:\s*"([^"]+)"', text)
        elif kind == "toml-version":
            m = re.search(r'^version\s*=\s*"([^"]+)"', text, re.M)
        else:
            name = kind.split(":", 1)[1]
            m = re.search(rf'^{name}\s*=\s*"([^"]+)"', text, re.M)
        if not m or m.group(1) != version:
            problems.append(f"{rel} 版本 != {version}")
    return problems


def _utf8_stdio() -> None:
    # Windows 下 stdout 为管道时默认 cp1252,print ✅/中文 会抛 UnicodeEncodeError
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass


def main() -> int:
    _utf8_stdio()
    version = read_version()
    if "--check" in sys.argv:
        problems = check(version)
        if problems:
            print("❌ 宿主产物不一致:")
            for p in problems:
                print("  -", p)
            return 1
        print(f"✅ 宿主产物与事实源一致(版本 {version})")
        return 0
    written = generate(version)
    print(f"✅ 生成完成(版本 {version}):{', '.join(written) if written else '无变化'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
