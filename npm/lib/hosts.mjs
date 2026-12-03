/**
 * 宿主注册表、互斥集合、规则模板渲染与安装指引（对齐 src/drogon_plugin/hosts.py）。
 */

export const REPO_URL = 'https://github.com/voidvec/drogon-claude-plugin'

export const HOSTS = {
  claude: { kind: 'bundle' },
  zcode: { kind: 'bundle' },
  codex: { kind: 'instruction', file: 'AGENTS.md' },
  cursor: {
    kind: 'skills+rulefile',
    skills_dir: '.cursor/skills',
    rule_file: '.cursor/rules/drogon-plugin.mdc',
    rule_format: 'cursor_mdc',
  },
  copilot: { kind: 'skills+instruction', skills_dir: '.agents/skills', file: 'AGENTS.md' },
  agents: { kind: 'skills+instruction', skills_dir: '.agents/skills', file: 'AGENTS.md' },
  gemini: { kind: 'instruction', file: 'GEMINI.md' },
  qoder: { kind: 'skills+instruction', skills_dir: '.qoder/skills', file: 'AGENTS.md' },
  codebuddy: { kind: 'skills+instruction', skills_dir: '.codebuddy/skills', file: 'CODEBUDDY.md' },
  trae: { kind: 'skills+instruction', skills_dir: '.trae/skills', file: 'AGENTS.md' },
  antigravity: {
    kind: 'skills+rulefile',
    skills_dir: '.agents/skills',
    rule_file: '.agents/rules/drogon-plugin.md',
    rule_format: 'antigravity_md',
  },
  windsurf: {
    kind: 'skills+rulefile',
    skills_dir: '.windsurf/skills',
    rule_file: '.windsurf/rules/drogon-plugin.md',
    rule_format: 'antigravity_md',
  },
  'copilot-github': {
    kind: 'skills+rulefile',
    skills_dir: '.github/skills',
    rule_file: '.github/instructions/drogon-plugin.instructions.md',
    rule_format: 'copilot_instructions',
  },
  cline: {
    kind: 'skills+rulefile',
    skills_dir: '.cline/skills',
    rule_file: '.clinerules/drogon-plugin.md',
    rule_format: 'plain_md',
  },
  opencode: {
    kind: 'skills+instruction',
    skills_dir: '.opencode/skills',
    file: 'AGENTS.md',
  },
  kiro: {
    kind: 'skills+rulefile',
    skills_dir: '.kiro/skills',
    rule_file: '.kiro/steering/drogon-plugin.md',
    rule_format: 'kiro_steering',
  },
}

export const ALL_HOSTS = ['claude', 'zcode', 'codex', 'cursor', 'gemini', 'qoder', 'codebuddy', 'trae']

export const OUR_DIR_CANDIDATES = [
  '.cursor/skills',
  '.cursor/rules',
  '.cursor',
  '.agents/skills',
  '.agents/rules',
  '.agents',
  '.trae/skills',
  '.trae/rules',
  '.trae',
  '.qoder/skills',
  '.qoder',
  '.codebuddy/skills',
  '.codebuddy',
  '.windsurf/skills',
  '.windsurf/rules',
  '.windsurf',
  '.github/skills',
  '.github/instructions',
  '.github',
  '.cline/skills',
  '.cline',
  '.clinerules',
  '.opencode/skills',
  '.opencode',
  '.kiro/skills',
  '.kiro/steering',
  '.kiro',
]

export const HOST_HINTS = {
  claude: 'claude plugin install .drogon-plugin --scope project(已用 marketplace 则 update drogon)',
  zcode: `ZCode 插件管理 → 添加 marketplace ${REPO_URL} → 安装 drogon`,
  codex:
    'codex plugin marketplace add voidvec/drogon-claude-plugin → codex plugin add drogon@drogon-claude-plugin;装后在 /plugins 面板 review & trust(信任前插件钩子不运行)',
  cursor: '重启 Cursor 打开本项目即生效(.cursor/skills 自动发现;或用 .cursor-plugin/marketplace.json 原生安装)',
  copilot: '在 VS Code 打开本项目即生效(AGENTS.md + .agents/skills 自动发现)',
  agents: '任何读取 AGENTS.md / .agents/skills 的工具打开本项目即生效',
  gemini: `gemini extensions install ${REPO_URL}(项目内 GEMINI.md 规则已即刻生效)`,
  qoder: 'Qoder 打开本项目即生效(.qoder/skills 技能通道 + AGENTS.md 规则)',
  codebuddy: 'CodeBuddy 打开本项目即生效(.codebuddy/skills 技能通道 + CODEBUDDY.md)',
  trae: 'Trae 打开本项目即生效(.trae/skills + AGENTS.md)',
  antigravity: `Antigravity App / CLI 打开本项目即生效(.agents/skills + .agents/rules/drogon-plugin.md);全局原生插件(含 hooks)请用 agy plugin install <本仓库路径>(参见 ${REPO_URL})`,
  windsurf: 'Windsurf (Cascade) 打开本项目即生效(.windsurf/skills + .windsurf/rules/drogon-plugin.md)',
  'copilot-github': 'GitHub Copilot 打开本项目即生效(.github/skills + .github/instructions/drogon-plugin.instructions.md)',
  cline: 'Cline 打开本项目即生效(.cline/skills + .clinerules/drogon-plugin.md)',
  opencode: 'OpenCode 打开本项目即生效(.opencode/skills + AGENTS.md)',
  kiro: 'AWS Kiro 打开并信任本项目即生效(.kiro/skills + .kiro/steering/drogon-plugin.md)',
}

export function parseHosts(spec) {
  if (!spec || spec === 'all') return [...ALL_HOSTS]
  const out = []
  for (const raw of String(spec).split(',')) {
    const h = raw.trim().toLowerCase()
    if (!h) continue
    if (!Object.prototype.hasOwnProperty.call(HOSTS, h)) {
      throw new Error(`未知宿主: ${h}(可用: ${Object.keys(HOSTS).join(', ')} 或 all)`)
    }
    out.push(h)
  }
  return out
}

export function renderRuleContent(fmt, agentsMd) {
  const templates = {
    cursor_mdc:
      '---\n' +
      'description: Drogon C++ 后端开发规则(异步回调/事件循环纪律 + Skill 路由)\n' +
      'globs:\n' +
      'alwaysApply: true\n' +
      '---\n\n' +
      agentsMd,
    antigravity_md:
      '---\n' +
      'trigger: always_on\n' +
      'description: "Drogon C++ 后端开发规则(异步回调/事件循环纪律 + Skill 路由)"\n' +
      '---\n\n' +
      agentsMd,
    copilot_instructions: '---\n' + 'applyTo: "**"\n' + '---\n\n' + agentsMd,
    kiro_steering: '---\n' + 'inclusion: always\n' + '---\n\n' + agentsMd,
    plain_md: agentsMd,
  }
  return templates[fmt] ?? templates.cursor_mdc
}

export function printHints(hosts) {
  console.log('   启用方式:')
  for (const h of hosts) {
    if (HOST_HINTS[h]) console.log(`     · ${h}: ${HOST_HINTS[h]}`)
  }
}
