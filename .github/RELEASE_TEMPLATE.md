# Release — drogon-claude-plugin

## What's new

本版本把插件从 Claude Code / ZCode / Codex 扩展到主流 coding agent 宿主，并把两个 CLI 收敛到同一套模块化架构。完整清单见仓库 `CHANGELOG.md` 的对应小节。

- **Antigravity（CLI & App）与 Cursor 原生插件**：新增 `.antigravity-plugin/`（含 `rules/AGENTS.md` 与 `hooks.json`）、`.cursor-plugin/`（marketplace + plugin + rules），可一键安装并在 CLI 与 App 间同步规则/钩子。
- **6 个新工作区宿主**：Windsurf/Cascade、GitHub Copilot 原生 `.github/`、Cline、OpenCode、AWS Kiro，与既有 Qoder / CodeBuddy / Trae 通道并列；双语 README 宿主矩阵同步。
- **npm CLI 模块化并补齐能力**：`lib/` 拆分与 PyPI 同构，`scan` / `hosts` 不再缺失，`--capabilities` 恢复 `cli` / `version` / `commands`；默认 `install` 与 PyPI 一致地落 8 家宿主并写 v3 安装戳。
- **规则单一事实源**：`docs/RULES.source.md` 生成全部宿主规则与清单，生成产物由 5 个扩到 12 个，漂移由 `gen-host-artifacts.py --check` 拦住。
- **官方 schema 校验**：`scripts/validate-plugins.py` 按 Antigravity / Cursor 官方规范校验清单，已接入 CI。
- **发版前门禁修复**：Cursor 规则文件 CRLF 回退为 LF、npm `--capabilities` 字段恢复、多宿主化后的两条测试基线更新。

## Assets

### PyPI — `drogon-claude-plugin`

```bash
pipx install drogon-claude-plugin   # 或 pip install
drogon-claude-plugin install
```

依赖内置资产（22 个技能 + 2 hooks + CLAUDE.md）。

### npm — `drogon-claude-plugin`

```bash
npx drogon-claude-plugin install
# 或全局: npm i -g drogon-claude-plugin && drogon-claude-plugin install
```

### Claude Code marketplace

```bash
claude plugin marketplace add https://github.com/voidvec/drogon-claude-plugin
claude plugin install drogon
```

## Checksums

- `dist/drogon_claude_plugin-*.whl` / `.tar.gz`（本 Release 附件）
- npm tarball 请见 npmjs.com 的 integrity 字段
