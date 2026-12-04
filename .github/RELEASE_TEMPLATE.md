# Release — drogon-skills

## What's new

本版本完成项目改名 **drogon-skills**（GitHub 仓库 + PyPI/npm 发行名 + CLI 命令），并把全部对外文案更新为多宿主口径。完整清单见仓库 `CHANGELOG.md` 的 0.7.0 小节。

- **发布物改名**：PyPI `drogon-claude-plugin` → `drogon-skills`，npm 包名与 bin 同步改名，CLI 命令统一为 `drogon-skills`。迁移：`pipx uninstall drogon-claude-plugin && pipx install drogon-skills`（npm 同理换包名重装）；已安装的项目内产物不受影响，`verify` 兼容旧清单。
- **仓库改名**：`voidvec/drogon-claude-plugin` → `voidvec/drogon-skills`，旧 URL 由 GitHub 301 重定向。
- **bundle 清单改名**：`.drogon-plugin/` 内 `.drogon-claude-plugin-v2.json` → `.drogon-plugin-manifest.json`，`verify` 对旧清单兼容读取（新名优先、旧名兜底），`upgrade` 后自动切换。
- **多宿主文案**：插件清单描述、双语 README 与 CLI docstring 统一为 16 宿主表述；修正 npm README 中「npm CLI 仅 Claude/ZCode bundle」的陈旧说明（npm CLI 与 PyPI CLI 宿主清单已完全一致）。
- **保持不变**：插件 id `drogon`（`claude plugin install drogon`）、marketplace 名、模块名 `drogon_plugin`、安装目录 `.drogon-plugin/`。

## Assets

### PyPI — `drogon-skills`

```bash
pipx install drogon-skills   # 或 pip install
drogon-skills install
```

依赖内置资产（22 个技能 + 2 hooks + CLAUDE.md）。

### npm — `drogon-skills`

```bash
npx drogon-skills install
# 或全局: npm i -g drogon-skills && drogon-skills install
```

### Claude Code marketplace

```bash
claude plugin marketplace add https://github.com/voidvec/drogon-skills
claude plugin install drogon
```

## Checksums

- `dist/drogon_skills-*.whl` / `.tar.gz`（本 Release 附件）
- npm tarball 请见 npmjs.com 的 integrity 字段
