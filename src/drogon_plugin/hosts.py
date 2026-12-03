"""宿主注册表、互斥集合、规则模板渲染与安装指引。"""

_REPO_URL = "https://github.com/voidvec/drogon-claude-plugin"

# 指令文件 = 用户可能自有的项目级文件(三态保护);规则文件 = ours-by-name
HOSTS = {
    "claude": {"kind": "bundle"},
    "zcode": {"kind": "bundle"},
    "codex": {"kind": "instruction", "file": "AGENTS.md"},
    "cursor": {
        "kind": "skills+rulefile",
        "skills_dir": ".cursor/skills",
        "rule_file": ".cursor/rules/drogon-plugin.mdc",
        "rule_format": "cursor_mdc",
    },
    "copilot": {"kind": "skills+instruction", "skills_dir": ".agents/skills", "file": "AGENTS.md"},
    "agents": {"kind": "skills+instruction", "skills_dir": ".agents/skills", "file": "AGENTS.md"},
    "gemini": {"kind": "instruction", "file": "GEMINI.md"},
    # 增强(N4/N5,第三轮):补投各自官方技能目录通道,指令文件通道保持不变。
    "qoder": {"kind": "skills+instruction", "skills_dir": ".qoder/skills", "file": "AGENTS.md"},
    "codebuddy": {"kind": "skills+instruction", "skills_dir": ".codebuddy/skills", "file": "CODEBUDDY.md"},
    # 回归(R10):Trae 官方规则是 .trae/rules/*.md,改走 skills + AGENTS.md 双通道。
    "trae": {"kind": "skills+instruction", "skills_dir": ".trae/skills", "file": "AGENTS.md"},
    # Antigravity CLI & App 工作区级落点(https://antigravity.google/docs/customization-discovery/):
    "antigravity": {
        "kind": "skills+rulefile",
        "skills_dir": ".agents/skills",
        "rule_file": ".agents/rules/drogon-plugin.md",
        "rule_format": "antigravity_md",
    },
    # Windsurf / Devin Desktop (https://docs.devin.ai/desktop/devin-local/customizations):
    "windsurf": {
        "kind": "skills+rulefile",
        "skills_dir": ".windsurf/skills",
        "rule_file": ".windsurf/rules/drogon-plugin.md",
        "rule_format": "antigravity_md",
    },
    # GitHub Copilot 原生 .github/ 通道(https://docs.github.com/en/copilot/reference/customization-cheat-sheet):
    "copilot-github": {
        "kind": "skills+rulefile",
        "skills_dir": ".github/skills",
        "rule_file": ".github/instructions/drogon-plugin.instructions.md",
        "rule_format": "copilot_instructions",
    },
    # Cline (https://github.com/cline/clinerules):
    "cline": {
        "kind": "skills+rulefile",
        "skills_dir": ".cline/skills",
        "rule_file": ".clinerules/drogon-plugin.md",
        "rule_format": "plain_md",
    },
    # OpenCode (https://www.skillsboard.sh/opencode-skills):
    "opencode": {
        "kind": "skills+instruction",
        "skills_dir": ".opencode/skills",
        "file": "AGENTS.md",
    },
    # AWS Kiro (https://kiro.dev/docs/steering/):
    "kiro": {
        "kind": "skills+rulefile",
        "skills_dir": ".kiro/skills",
        "rule_file": ".kiro/steering/drogon-plugin.md",
        "rule_format": "kiro_steering",
    },
}

# `all` 的互斥规则(评审 #7):claude/zcode/codex/gemini/cursor 已有技能分发通道,
# 不落 .agents/skills,避免 ZCode/VS Code 重复发现同名技能。
ALL_HOSTS = ["claude", "zcode", "codex", "cursor", "gemini", "qoder", "codebuddy", "trae"]

# 卸载时可能需要清理空目录的候选(仅当为空时删除)
_OUR_DIR_CANDIDATES = [
    ".cursor/skills",
    ".cursor/rules",
    ".cursor",
    ".agents/skills",
    ".agents/rules",
    ".agents",
    ".trae/skills",
    ".trae/rules",
    ".trae",
    ".qoder/skills",
    ".qoder",
    ".codebuddy/skills",
    ".codebuddy",
    ".windsurf/skills",
    ".windsurf/rules",
    ".windsurf",
    ".github/skills",
    ".github/instructions",
    ".github",
    ".cline/skills",
    ".cline",
    ".clinerules",
    ".opencode/skills",
    ".opencode",
    ".kiro/skills",
    ".kiro/steering",
    ".kiro",
]

_HOST_HINTS = {
    "claude": "claude plugin install .drogon-plugin --scope project(已用 marketplace 则 update drogon)",
    "zcode": f"ZCode 插件管理 → 添加 marketplace {_REPO_URL} → 安装 drogon",
    "codex": (
        "codex plugin marketplace add voidvec/drogon-claude-plugin → "
        "codex plugin add drogon@drogon-claude-plugin;"
        "装后在 /plugins 面板 review & trust(信任前插件钩子不运行)"
    ),
    "cursor": "重启 Cursor 打开本项目即生效(.cursor/skills 自动发现;或用 .cursor-plugin/marketplace.json 原生安装)",
    "copilot": "在 VS Code 打开本项目即生效(AGENTS.md + .agents/skills 自动发现)",
    "agents": "任何读取 AGENTS.md / .agents/skills 的工具打开本项目即生效",
    "gemini": f"gemini extensions install {_REPO_URL}(项目内 GEMINI.md 规则已即刻生效)",
    "qoder": "Qoder 打开本项目即生效(.qoder/skills 技能通道(N4 新增)+ AGENTS.md 规则)",
    "codebuddy": "CodeBuddy 打开本项目即生效(.codebuddy/skills 技能通道(N5 新增)+ CODEBUDDY.md)",
    "trae": "Trae 打开本项目即生效(.trae/skills + AGENTS.md;旧 .trae/rules/*.mdc 已撤,R10)",
    "antigravity": (
        "Antigravity App / CLI 打开本项目即生效(.agents/skills + .agents/rules/drogon-plugin.md);"
        f"全局原生插件(含 hooks)请用 agy plugin install <本仓库路径>(参见 {_REPO_URL})"
    ),
    "windsurf": "Windsurf (Cascade) 打开本项目即生效(.windsurf/skills + .windsurf/rules/drogon-plugin.md)",
    "copilot-github": "GitHub Copilot 打开本项目即生效(.github/skills + .github/instructions/drogon-plugin.instructions.md)",
    "cline": "Cline 打开本项目即生效(.cline/skills + .clinerules/drogon-plugin.md)",
    "opencode": "OpenCode 打开本项目即生效(.opencode/skills + AGENTS.md)",
    "kiro": "AWS Kiro 打开并信任本项目即生效(.kiro/skills + .kiro/steering/drogon-plugin.md)",
}


def _parse_hosts(spec: "str | None") -> list:
    if not spec or spec == "all":
        return list(ALL_HOSTS)
    hosts = []
    for h in spec.split(","):
        h = h.strip().lower()
        if not h:
            continue
        if h not in HOSTS:
            raise ValueError(f"未知宿主: {h}(可用: {', '.join(HOSTS)} 或 all)")
        hosts.append(h)
    return hosts


def render_rule_content(fmt: str, agents_md: str) -> str:
    """按宿主官方规则格式渲染规则文件内容。"""
    templates = {
        "cursor_mdc": (
            "---\n"
            "description: Drogon C++ 后端开发规则(异步回调/事件循环纪律 + Skill 路由)\n"
            "globs:\n"
            "alwaysApply: true\n"
            "---\n\n" + agents_md
        ),
        "antigravity_md": (
            "---\n"
            "trigger: always_on\n"
            'description: "Drogon C++ 后端开发规则(异步回调/事件循环纪律 + Skill 路由)"\n'
            "---\n\n" + agents_md
        ),
        "copilot_instructions": (
            "---\n"
            'applyTo: "**"\n'
            "---\n\n" + agents_md
        ),
        "kiro_steering": (
            "---\n"
            "inclusion: always\n"
            "---\n\n" + agents_md
        ),
        "plain_md": agents_md,
    }
    return templates[fmt]


def _print_hints(hosts: list) -> None:
    print("   启用方式:")
    for h in hosts:
        hint = _HOST_HINTS.get(h)
        if hint:
            print(f"     · {h}: {hint}")
