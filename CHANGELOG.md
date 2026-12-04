# Changelog

本项目遵循 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/) 与 [Semantic Versioning](https://semver.org/lang/zh-CN/)。

发布流程：**把 `[Unreleased]` 归档为 `## [X.Y.Z] - YYYY-MM-DD` → 改 `VERSION`（版本号唯一事实源）→ `python scripts/gen-host-artifacts.py` 同步其余各处（7 条版本字段 + 12 个生成产物；勿手改任何清单版本号）→ 过门禁（`gen-host-artifacts.py --check`、`check-consistency.py`（含 CHANGELOG 归档项）、`pytest tests/`）→ 提交 → 打 tag `vX.Y.Z` 推送**（tag 名必须与 `VERSION` 一致，publish.yml 已加断言），CI 自动发布 PyPI + npm + GitHub Release。

## [Unreleased]

## [0.7.0] - 2026-12-04

### Changed — 项目改名 drogon-skills（仓库 + PyPI/npm 包名）

- **GitHub 仓库改名**：`voidvec/drogon-claude-plugin` → `voidvec/drogon-skills`（旧 URL 由 GitHub 301 重定向）。
- **发布物改名**：PyPI 发行名与 console script、npm 包名与 bin 统一 `drogon-claude-plugin` → `drogon-skills`；CLI 命令、`pipx install drogon-skills` / `npx drogon-skills install` 安装命令随之更新。
- **bundle 完整性清单改名**：`.drogon-plugin/` 内 `.drogon-claude-plugin-v2.json` → `.drogon-plugin-manifest.json`；`verify` 对旧清单兼容读取（新名优先、旧名兜底），`upgrade` 重装后即换新名，老安装无需任何手工迁移。
- **保持不变**：插件 id `drogon`（`claude plugin install drogon`）、marketplace 名 `drogon-claude-plugin`（Codex 安装命令 `codex plugin add drogon@drogon-claude-plugin` 依赖它）、模块名 `drogon_plugin`、安装目录 `.drogon-plugin/`、安装戳 `.drogon-plugin-install.json`。
- **老用户迁移**（下个版本发布后）：`pipx uninstall drogon-claude-plugin && pipx install drogon-skills`；npm 同理 `npm rm -g drogon-claude-plugin && npm i -g drogon-skills`。已安装的项目内产物不受影响。
- **文案更新为多宿主口径**：插件清单描述（`.claude-plugin` / `.zcode-plugin` / marketplace.json）、双语 README 与 CLI docstring 从「Claude Code / ZCode 双宿主」更新为 16 宿主表述；修正 npm README 中「npm CLI 仅 Claude/ZCode bundle 安装」的 v0.3.0 陈旧说明（v0.6.0 起 npm CLI 与 PyPI CLI 同构多宿主，16 家宿主清单完全一致）。

## [0.6.0] - 2026-12-03

### Added — 多宿主扩展（Antigravity / Cursor 原生插件 + 6 个新工作区宿主）

- **Antigravity（CLI & App）原生插件**：新增 `.antigravity-plugin/plugin.json`（按官方 `plugin.json` schema，`additionalProperties: false`）、`rules/AGENTS.md`、`hooks.json`（`PreToolUse` 调 `scripts/antigravity-hook.py`，与 Claude Code 的 PostToolUse 扫描同口径）与 `assets/logo.svg`；CLI 与 App 间由同一份规则/钩子声明自动同步。工作区级落点 `--host antigravity` → `.agents/skills/` + `.agents/rules/drogon-plugin.md`。
- **Cursor 原生插件**：新增 `.cursor-plugin/plugin.json` + `.cursor-plugin/marketplace.json`（Customize → From GitHub Repository 一键安装）与 `.cursor-plugin/rules/drogon-plugin.mdc`；原有工作区级 `--host cursor` 通道保留。
- **新增工作区宿主**：Windsurf/Cascade（`.windsurf/skills` + rules）、GitHub Copilot 原生 `.github/` 通道（`.github/skills` + instructions）、Cline（`.cline/skills` + `.clinerules`）、OpenCode（`.opencode/skills` + `AGENTS.md`）、AWS Kiro（`.kiro/skills` + steering）。双语 README 宿主矩阵同步。
- **插件规范校验器** `scripts/validate-plugins.py`：严格对照 Antigravity / Cursor 官方 schema 校验清单与规则文件，环境内存在 `agy` 时追加 `agy plugin validate`；已接入 CI（含清单 JSON 与 `hooks.json` 解析）。

### Changed — 两个 CLI 模块化并对齐能力契约

- **PyPI CLI 拆分**为 `cli.py`（分发）+ `fs_ops.py` / `hosts.py` / `installer.py` / `scanner.py`；**npm CLI 同构拆分**为 `bin/cli.js` + `lib/{hosts,fs-ops,installer,scanner}.mjs`，`files` 列表加入 `lib/`。
- **npm 补齐 `scan` / `hosts`**，`plugin-capabilities.json` 的 `known_gaps.npm` 由「缺 scan/hosts」收敛为 0 缺口；`--capabilities` 恢复机器可读的 `cli` / `version` / `commands` 字段。
- **npm 默认 `install` 与 PyPI 一致**：落到 8 家工作区宿主（`ALL_HOSTS`）并写 v3 安装戳；`--host` 仍可精确收敛。跨 CLI 的 `upgrade` 以落盘戳为准，不按 `ALL_HOSTS` 扩围。

### Added — 规则单一事实源

- `docs/RULES.source.md` 成为 `CLAUDE.md` / `AGENTS.md` / `GEMINI.md` / `rules/AGENTS.md` 的唯一事实源；生成器产物由 5 个扩到 12 个（新增 Antigravity、Cursor、Codex 原生清单与规则文件）。

### Fixed — 发版前门禁修复

- **`.cursor-plugin/rules/drogon-plugin.mdc` 换行污染**：提交进仓库的版本带 CRLF，生成器按 LF 读写因此 `--check` 判漂移；已按 F13 口径重新生成（LF）。
- **npm `--capabilities` 字段回退**：模块化重写时丢了 `cli` / `version` 字段，能力契约测试见红；已恢复。
- **多宿主化后的两条测试基线**：残缺包诊断用例改为连同 `lib/` 一起复制（否则 Node 在 import 阶段就 `ERR_MODULE_NOT_FOUND`，测不到缺资产路径）；npm 装后 py `upgrade` 的 F6 用例改为单宿主 `cursor` + 断言安装戳不扩围。
- **Windows 检出换行**：`.gitattributes` 漏了 `*.mdc`，Cursor 规则在 Windows 检出为 CRLF，使 `gen-host-artifacts.py --check` 在 clean checkout 上误红；补 `*.mdc text eol=lf`，与既有全仓库文本 LF 策略对齐。
- **CI 下界作业**：`ubuntu-latest` 已升至 26.04，`setup-python` 无 3.9 构建；`requires-python >= 3.9` 的下界作业改钉 `ubuntu-22.04`。

## [0.5.1] - 2026-11-13

### Fixed — 基线内事实错误（drogon v1.9.13 就写错的结论，报告 B1–B45 / C1–C8）

逐条证据、被推翻的代理结论与"本轮明确不处理"见 `docs/BASELINE-V1.9.13-FACT-ERRORS.md`；范围纪律是**只改在 v1.9.13 就已不成立的陈述**，不借机把基线抬到 1.9.14。

- **防错钩子自身给了错答案**（B1–B3）：`CFG.002` 在 `redis_clients` 段把唯一正确的 `username` 报 error（`ConfigLoader.cc:614` 证明 Redis 6.0 ACL 用的就是这个键）、`CFG.001` 把合法回落键 `password` 报 error、`CPP.008` 把编译不过的 `session->operator[]` 描述成"可用但危险"。现 `CFG.002` 按段判定（只在 `db_clients` 报 error，消息明写 redis 段的 `username` 别改；两个分支都有步数上界，沿用第四轮 F1 的 ReDoS 教训），`CFG.001` 降为 warning，`CPP.008` 文案改为"无此成员，读用 `getOptional`/`get`，写用 `modify`"；三条各配回归用例。
- **不存在的 API / 配置键 / 反向禁令**（B4–B29）：`logfile_size`(真实键 `log_size_limit`)、`findByCriteria`、`req->getLoop`、`:param` 路径语法、`drogon::orm_lib` / `drogon::redis_client`(只导出 `Drogon::Drogon`)、`registerPathAdvice`、`execCommand<T>` 与 `client->get/set` 这类按命令命名的假方法、"抛异常进 catch 即触发回滚"(实证 `TransactionImpl.cc:37-88` 析构**无条件** commit)、"simple 控制器无法区分 HTTP 方法"、"`{% %}` 是 `[[ ]]` 的别名"、"测试目录被递归扫描"、`--namespace` 假选项等，共 26 处改写为可用结论。
- **冒领公开仓库坐标**（B30）：把私有 `pay-plugin` 的文件写成 drogon 自己的 `examples/pay-server/main.cc` / `config.json`——v1.9.13 的 `examples/` 下没有该目录，用户照路径去翻官方仓库翻不到，会把整段结论一起弃用。现去掉伪装坐标，可自证的部分交给紧跟的最小样例；正文其余 6 处 `examples/...` 已逐一验证在 tag 里存在。
- **补审首轮漏掉的 11 个技能**（B31–B42，交付前追加 3 个只读对撞组，再核 172 处引用）：`connection_number` **默认 1** 而非 10（不写就只有一条连接，`:557`）、SQLite 的 `connection_number > 1` 是合法配置却被写成"必须为 1"、SQLite 的 `host`/`port` 是**静默丢弃**而非报错、`loadConfigFile` 抛的全是配置文件层面错误（**数据库连不上它管不到**）、db 段把 `password` 列进禁止键、`forwardCoro(req, "host:port")` 缺 scheme 会造出什么都没设置的客户端而**静默失败**（`HttpClientImpl.cc:171-184`）、反向代理模板用引用参数收 `req` 与自家"裸协程必须按值"规则自相矛盾、`trantor::EventLoop::TimerId` 这个嵌套别名不存在（是命名空间级 `trantor::TimerId`）、session 门禁模板读一个 login 从没写过的 `loggedIn` 键导致**永远 401**、`addCookie` 漏 `= 0`、`getFiles()` 漏尾部 const、监控文档自称"所有 API 均已源码核对"却给私有仓库坐标。
- **交付前评审补漏（B43–B44，扫描面盲区）**：README 双语版的技能矩阵仍在推销 `:param`（CLAUDE.md 首轮已改对，README 是同一条错误的另一处落点，而它是用户读到的第一份能力清单）；`drogon-setup-config/SKILL.md` 的 `log_level` 写"默认 `INFO`"混淆了技能默认与 drogon 源码默认 `DEBUG`（`ConfigLoader.cc:168`），同技能「错误处理」段的"非法级别返回错误消息"是**本技能**的入参校验，drogon 侧 `:169-184` 没有 `else` 分支、非法值不报错也不改级别。
- **能编译通过的未定义行为**（B45，首轮"jsoncpp 不在 clone 里、无法取证"这一档本轮补到证据后推翻）：`drogon-gen-filter` 的 auth 模板用 `Json::Value({{"error", "unauthorized"}})` 造错误体，读者以为得到 `{"error":"unauthorized"}`。实测 jsoncpp `Value` **没有** `initializer_list` 构造（`1.9.5/1.9.6/1.9.7/master` 的 `value.h` 均 0 命中），该写法转而匹配 `Value(const String &)`，用**两个无关字面量的首尾指针**构造 `std::string`——`clang++ -fsyntax-only` 退出码 0，AST dump 定死选中的正是 `string(const char*, const char*, allocator)`。本批次唯一**写法本身即未定义行为**的一条（同族 B14/B36/B39 同样能编译且静默出错，但那三处是合法接口走错分支），改成 `Json::Value body; body["error"] = ...` 并新增钩子规则 `CPP.010`（正则 `\bJson::Value\s*[({]\s*\{`，无嵌套量词；病态输入实测为线性代价——锚点重复文本 300KB→2.4ms、600KB→4.9ms、1.2MB→10.0ms、2.4MB→20.2ms，与同长度无锚点文本 600KB→3.0ms 同阶）兜底，覆盖形态由 `JSON_UB_SPELLINGS` 6 种拼写参数化钉住、逐键赋值的正向对照另测不误报。
- **证据行号漂移**（C1–C8）：8 处结论正确但行号错的引用收紧到 tag 原文实读位置（含 `HttpControllersRouter.cc:193-225`、`model_cc.csp:223`、`HttpAppFrameworkImpl.cc:631-686`）；交付前评审又纠出 1 处（`MultiPart.h` 的 `getFiles()` 声明在 `:131`，`:129-130` 是它的两行 `///` 注释）。
- **新增两层文档守卫** `tests/test_skills_facts.py`（交付时实测 86 用例）：33 个假 token 回流即红、46 条"正确结论必须还在原文件"防止"删掉错的就算改完"，外加僵尸豁免检测与豁免机制自身的正负对照。对 HEAD 文本逐个复验过新增 token：**33 个里 31 个在修复前确实红**（例如 `examples/pay-server` 命中 2 行），**2 个例外是 `client->get(` 与 `client->set(`**——HEAD 从来没这样写过 B28 的错误（原文是"所有操作（`set`/`get`/`lpush` 等）都是异步的"），所以这两条不是"抓到存量错误"，而是防同一种臆造 API 换一种更具体的写法回流；本轮把它们点名写进 redis-config:189 的禁止条目，正因如此那一行需要 3 个各点名 token 的豁免标记。
- **守卫自身加固五处**（评审指出盲区后落实）：`SCAN_GLOBS` 由 45 文件扩到 49（新增 `README*.md` 与生成产物 `AGENTS.md`/`GEMINI.md`，后者兼作"忘重新生成"的对拍）；扫描面本身有 canary 用例，但要按它的四条分工读——`SCAN_GLOBS` 改小会让根文件断言红、被 needle 点名的文件改名会让那条 needle 红、而**没有任何 needle 的 `references/*.md` 改名不会红**（盲区已如实登记在报告 §4；但改扩展名会让 `>=49` 红，改无 needle 的 `SKILL.md` 会让 `==22` 红，这两类不是盲区）；登记表数量本身也有 canary（`test_fact_registries_have_declared_sizes` 写死 33/46/3，否则删一条 needle 只是少一条用例、不会变红），且数量之外还校验 token/理由/needle 非空白与 REQUIRED 无重复条目，堵住"数字对得上但内容被清空"的退化；反面示例的放行由行级裸标记改为**点名 token** 的 `<!-- fact-guard-waived:TOKEN -->`（7 行 10 个标记，并额外抓"在不扫描该 token 的文件里挂标记"这种纯装饰豁免），杜绝"一行里豁免了没写出来的其它假 token"——交付前第二轮评审在这里实测出一个**死分支**：判"该行确实写了这个 token"时没先剥掉标记文本，而标记名本身就叫那个 token，所以豁免一个正文里不存在的词也会被判合法；已抽出 `_strip_markers()` 修掉并用合成文本正反对照锁死；三个中文散文型 token 用 `FILE_SCOPE` 限定到真正说过错话的目录，并把 B7/B40 原来"写了但没实现"的守卫声明补成 5 条真 needle。
- 连带：`CLAUDE.md` 路由表两行随正文改写，`AGENTS.md` / `GEMINI.md` 重新生成，`npm/assets` 与 `drogon_plugin_assets` 已双向对拍。

### Fixed — 发版工作流的失败语义

- **GitHub Release 此前排在 PyPI/npm 之后**,任一渠道失败都会让作业中断、Release 被 skipped:发布 v0.5.0 时 npm 返回 403(注册中心要求带 2FA-bypass 的 granular token),结果 PyPI 0.5.0 已上线而 Release 与 wheel/sdist 附件根本没建出来——对外变成"包能装但找不到发布说明"的半发版。现把 Release 步骤前移到构建之后、两个渠道之前,并由 `tests/test_release_workflow.py` 锁死该顺序。

### Documentation — v0.5.0 发版实况与 npm 凭证尾项

- `docs/ROUND4-INCREMENTAL-CORRECTNESS-REVIEW.md` 新增 §4:补记 0.5.0 三渠道实况(含"重跑会重新构建、Release 附件需与 PyPI 首轮文件对拍 sha256"这一处置),并登记 **0.6.0 待办 = npm Trusted Publishing(OIDC)**;其中硬门槛是 npm CLI ≥ 11.5.1,而本仓库 workflow 用 `node-version: '20'`(自带 npm 10.x 会静默降级回 token 路径),连同 npm 侧一次性人工配置一起写明,避免照抄官方片段后误以为已切换认证方式。

### Fixed — 私有仓库坐标内联化（报告 PRIVATE-COORDS-INLINE）

- **用户翻不到的私有坐标当证据**：7 个技能文件里 34 处技术结论用 pay-plugin/authforge 的 `文件:行号` 作可复核证据（如 `PayPlugin.cc:107`、`tests/CMakeLists.txt:46`、`apps/server/config/config.json:127-134`），用户拿不到这两个私有仓库，照坐标翻不到会把整段结论一起弃用。现外科手术式剥离全部 34 处（30 处与仓库名同行 + 4 处裸坐标：plugin:228/238 的 `PayPlugin.cc:NN`、monitoring:97 的 `PayAuthMetrics.h/.cc`），技术结论交内联样例或同行 drogon 源坐标自证，仓库名降为"落地经验"署名；同行的 drogon 坐标（`HttpAppFrameworkImpl.cc:631-686`、`Hodor.cc:76-80`、官方 `examples/redis_cache/test/test_main.cc:1`）与 REQUIRED needle（`find_package(Drogon CONFIG REQUIRED)` 等）原样保留。
- **新增两层坐标守卫**（`tests/test_skills_facts.py`，独立于既有 33/46/3 三表）：①私有名同行 + 非 drogon 源坐标即红（allowlist 放行 5 basename + 1 官方示例全路径）；②特征私有 basename `PayPlugin.cc`/`TestConfigHelper.h`/`PayAuthMetrics.cc`/`PayAuthMetrics.h` 带坐标 anywhere 即红（denylist，已对 tag clone 核实 drogon 全树 0 命中、无碰撞），兜住同行无仓库名的裸坐标；denylist 正则由集合派生（单一事实源）。数量 canary 锁死 5/1/4，合成正对照 9 条放行（allowlist 6 条目各一条锁拼写）、反对照 10 条红（4 个 denylist basename 各一条独立对照，防错拼其一仍被另一命中而静默放行）；整改后对 HEAD 两层均 0 命中（实测整改前第一层 30 红/9 放行、第二层 14 命中）。通用名裸坐标（无仓库名且与 drogon 同名）与全角冒号/冒号后空格变体的固有边界如实登记在报告 §5（当前 0 落点）。

## [0.5.0] - 2026-11-07

### Fixed — 发布正文（GitHub Release body）说谎与占位

- **`.github/RELEASE_TEMPLATE.md` 是 publish.yml 的 `body_path`**,每次发版的 Release 正文就是它,却不在任何计数门禁里:技能数还写着"17 技能"(事实源 `skills/` 目录 22 个),`## What's new` 是未填的占位注释——**v0.4.0 的 Release 正文实证已把这两条原样对外发布**。现补全本版亮点、按事实源改正计数,并把该文件纳入 `check-consistency` 的计数清单(注入"17 个技能"实测见红),另加"占位未填即红"的守卫。

### Fixed — 第四轮批次④（CI 引用形态守卫 / 发版语义与归档门禁，报告 F14–F15）

登记依据见 `docs/ROUND4-INCREMENTAL-CORRECTNESS-REVIEW.md` §3 批次④；逐条先见 RED 再修。

- **flow-mapping 写法的 `uses:` 不再漏抓**（F14）：`test_ci_pinning` 的行解析只认块式 `- uses:` / `uses:`,而 `- {uses: actions/checkout@v4}` 是等价合法 YAML(GitHub 照样解析成引用)——未固定的引用正好可以藏在这个形态里带着 secrets 跑 CI。现识别 flow 上下文并把值切到首个 `,`/`}`/`]`(后继键或容器闭合)为止,配端到端对照"把 flow 形态塞进 workflow 必须报出 offender,而不是安静放行"。**评审前提证伪部分**:报告里"大写 `USES:` 绕过"一条经核实不成立(Actions 键名大小写敏感,`USES:` 不是合法键),因此只做流式形态这一半。
- **SHA 钉住与注释版本对应性校验**（F14）：离线守卫只能证明"固定行后面写了个版本号",证明不了那个版本号确实指向这个 SHA——注释说谎、把 tag 挪去别的提交、或升级时只改 SHA 不改注释,此前全程无信号。新增 `scripts/check-action-pinning.py` 作为该校验的唯一实现(测试与 CI 共用):按仓库 `git ls-remote` 取全量 refs(附注 tag 的 `^{}` 提交对象优先于 tag 对象),把每条固定行的 SHA 与行尾声称的 tag/分支比对,报四类问题(无法核实/注释无版本号/上游无这些 ref/SHA 与任一声称版本都不对应)。判据是"SHA 至少对应**一个**声称版本"——人写升级注记常同时出现新旧版本号(`bumped from v4.3.0 to v4.4.0`),只取首个 token 会把正常注记判成假红(评审实证),而整条注释说谎时全不对应仍判红。refs 取不回时 **fail-closed** 报错而非静默跳过;一条固定引用都没解析到时同样判红(守卫空转不等于通过)。CI 侧挂独立作业 `Action pinning audit (ubuntu)` 单点出网,避免 9 个矩阵作业各刷一遍上游 refs。本地实跑:12 条固定引用(5 个上游仓库)全部对应。dependabot 按评审决定**不引入**。
- **CHANGELOG 归档门禁**（F15）：`[Unreleased]` → `## [X.Y.Z] - 日期` 这一步此前只写在发布流程散文里,漏归档、日期缺失、`2026-13-45` 这类非法日期、小节重复、小节乱序都没有任何信号——而 GitHub Release 正文与 PyPI 描述都取自这里。`check-consistency` 新增第 15 项"CHANGELOG 已归档当前版本"(版本从 `VERSION` 单一来源读),含"小节被整体删掉也要红"的假绿防线;在真实 CHANGELOG 上把 `## [0.4.0] - 2026-09-24` 改成 `## [0.4.0]` 注入漂移,端到端见红后已还原。评审补漏两处解析缺陷:①版本捕获原本允许跨行,畸形小节 `## [0.4.0` 会把后面真小节一路吞掉,使"当前版本未归档"伪装成"无任何小节";②小节头只要写法偏离规范(`## [0.3.0] - 2026-10-01 [YANKED]`、`## [0.4.0]-2026-09-24` 无空格、`20260924` 紧凑日期)就整行不匹配,那节会**静默退出**重复/乱序对拍——历史小节靠这个能绕过门禁,现改为凡 `## [语义化版本]` 都进集合、日期只认 `YYYY-MM-DD` 字面形态(顺手消掉 `fromisoformat` 在 3.9 与 3.11+ 对紧凑日期结论不一致的档位漂移)。
- **CHANGELOG 头部发布流程措辞**（F15）：原写"同步四处版本号(`plugin.json`/`__init__.py`/`pyproject.toml`/`npm/package.json`)",照做会漏掉另外几处——现实是版本单一来源 `VERSION`,一条 `python scripts/gen-host-artifacts.py` 同步 7 条版本字段与 5 个生成产物。头部改为完整链路(归档 → 改 VERSION → 同步器 → 门禁 → tag),并配守卫防止再漂回手改口径。**评审实证**:首版把条数写成 8(实为 7 条规则、涉 6 文件,`__init__.py` 占两条),而措辞守卫只查关键词不查数字——现新增"头部数字与 `len(SYNC_RULES)`、生成产物字典实数对拍"的测试,数字再错就是红。

### Fixed — 第四轮批次③（钩子执行位 / 崩溃孤儿回收 / 戳收敛 / 逐技能校验 / 生成器换行符，报告 F8–F9、F11–F13）

登记依据见 `docs/ROUND4-INCREMENTAL-CORRECTNESS-REVIEW.md` §3 批次③；逐条先见 RED 再修。

- **钩子文件落地执行位**（F8/V9）：`_copy_assets` 用 `shutil.copy2`,mode 继承自随包资产,而 wheel 装进 `site-packages` 后是否保留 POSIX 执行位本地无从实证(V7 遗留疑云,Windows 无 x 位语义)。现在显式对 4 个钩子入口 `os.chmod 0o755`,与 npm 侧 P2 修复同口径(跨平台可断言的单元守卫 + `dev-smoke-test.py` 里新增 POSIX-only 落地检查)。**V9 实证已完成**:CI 的 ubuntu 与 macos CLI smoke 都跑到并通过了"安装后 bundle 内 4 个钩子入口带 0o111"的断言,即最终交付状态可执行不依赖源是否带位(V7 的"wheel 是否保位"问题因此变成不必要的前提)。
- **崩溃孤儿 `*.old-<pid>` 回收**（F9）：批次①的改名备份只在当次安装成功收尾时删除;进程被 SIGKILL/断电留下的 `.drogon-plugin.old-<pid>`、`drogon-<skill>.old-<pid>` 此前永不回收。现在 `install` 开头主动清理非本次 pid 的陈旧项,`verify` 只提示不删除(避免撞上正在进行的换页)。
- **安装戳 skipped 记录收敛**（F11）：`_prune_stamp` 此前只看文件存在性,把"skipped"(从未写过的用户自有文件)当资产留存——在用户已有 `AGENTS.md` 上装 codex 再卸载,戳以 `hosts:[], instruction_files:{AGENTS.md:"skipped"}` 残留项目里永不归零。现在 skipped 一律剔除,只剩 skipped 时戳随卸载一并删除。
- **verify 逐技能查 SKILL.md / 宿主技能目录共存不误报**（F12）：`_skills_ok` 此前按目录计数相等判定,①空壳技能目录(SKILL.md 被删、目录还在)静默放行,与 npm 侧逐个查 SKILL.md 的口径不一致;②`.agents/skills` 这类宿主技能目录与用户自有技能共存是常态,严格相等会把已装成功的宿主长期误报成"—"。改为只核对随包技能名都在且各带 SKILL.md;bundle 私有 `skills/` 目录同步补 npm 同款逐目录报缺(哈希账本已能覆盖的场景不重复报,新增的用例覆盖非 bundle 宿主这条此前无人管的缺口)。顺带发现并修正更深的对账缺口:安装戳记录的宿主若产物坏了,此前只要任一宿主显示 ✅(哪怕只是共享 `AGENTS.md` 带来的假阳性)verify 就整体放行——现在逐条比对戳内 `hosts`,记录已装但实际不可用的宿主进 `problems`。
- **生成器显式 LF 写出**（F13）：`gen-host-artifacts.py` 用文本模式 `write_text`,Windows 本机跑一次生成器,5 个宿主产物文件就成了 CRLF;`sync-assets.py` 用 `copy2` 原样搬运字节(不过 git 的 clean 过滤器),CRLF 一路带进 `npm/assets`、`drogon_plugin_assets`,连本地构建的 wheel 都受影响(发布走 ubuntu CI 重生成所以线上无恙,但本机诊断仍暴露)。生成/校验两处读取都按原始字节比对,让已污染的文件能被"自愈"改写而非长期假绿;本仓库已污染的 5 个工作树文件已重生成为 LF。
- **批次③ CI 补课：版本下界与 POSIX 签名**（PR #8 首跑实测；本地 py3.14 门禁 205 全绿,两类失败都不在本地默认解释器上暴露）：①F13 首版用 `Path.read_text(newline=)`/`Path.write_text(newline=)`,这两个参数分别要 3.13+/3.10+,而本仓库 `requires-python >=3.9`(CI ubuntu 钉 3.9,publish 用 3.11)——3 处调用点统一收进 `open(..., newline=)` 的读写助手(各版本都有)。这条在本机用 3.11 解释器可复现(`TypeError: Path.read_text() got an unexpected keyword argument 'newline'`),修后 3.11 上 `--check`/`generate()`/CRLF 自愈三件事逐一验过;另给 `scripts/`、`src/drogon_plugin/`、`hooks/` 加静态守卫测试锁死这个 API 面,守卫自带正负例(open 写法不报、Path 写法必报)且断言"扫到文件数 > 0",防空转假绿。②F8 的测试替身签名过窄:POSIX 上 `shutil.copy2` 会经 `copystat` 以 `os.chmod(dst, mode, follow_symlinks=...)` 调用同一个被 monkeypatch 的函数,而 Windows 上 copy2 走 CopyFile2 快路径根本不调,所以本地是假绿——补丁改为容忍关键字实参(这条只能靠 CI 复现)。

### Fixed — 第四轮批次②（互操作顺序 / upgrade 范围 / 解码泄漏 / 双语矩阵，报告 F5–F7、F10）

- **npm uninstall 判定前置**（F5）：旧顺序"先删 `.drogon-plugin` 后读 v3 戳"会把混合安装（如 claude+agents）的 bundle 删掉，留下 bundle 缺失而戳宣称 claude/zcode 已装的说谎状态。现在先判账本：无戳（npm 自装自卸）或纯 bundle → bundle+戳全清；混合/损坏戳 → **bundle、legacy、戳一概不动**，提示交由 PyPI CLI 收尾（含损坏戳正向对照测试）。
- **py upgrade 认 v2 bundle 布局**（F6）：npm 装的项目无 v3 戳，upgrade 曾按"无戳退化全量"凭空落下 8 家宿主产物。现在无 v3 戳但检出 bundle 布局（v2/legacy）→ 范围收敛为 claude,zcode；完全无产物才全量。
- **非 UTF-8 用户文件三条泄漏路径**（F7）：上轮只修了卸载剥段——①`verify` 遇 GBK 化 `AGENTS.md` 直接 traceback；②`install` 遇解不动的既有指令文件整批失败；③legacy 卸载读 `CLAUDE.md` 崩溃。三处统一按"读不动=不碰"：verify 显示宿主 `—`、install 视为用户文件 skipped+告警、legacy 保留文件。
- **README 双语矩阵漂移**（F10）：zh-CN 宿主矩阵 Qoder/CodeBuddy 行与 CLI 表行补投 `.qoder/skills`/`.codebuddy/skills`（N4/N5 此前只改了英文侧，"README 已标注"至此才双语属实）；`check-consistency` 的"双语 README 结构对齐"项扩为**宿主矩阵路径单元格对拍**（一行漂移即红，含两文件同错的假绿防线，注入漂移实测见红）。
- 测试基线变更：批次④的 L1 混合宿主对照测试随 F5 语义更新（断言 bundle **保留**而非删除）。

### Docs — 第四轮评审（诊断报告，未整改）

- `docs/ROUND4-INCREMENTAL-CORRECTNESS-REVIEW.md`：对 v0.4.0 后 10 提交增量做四轴对抗评审。上轮声称项全部复核成立；新增 F1–F15（高危 4：钩子正则 ReDoS 实测 42s/62s、回滚三态失败分支可毁在用 bundle/备份/用户技能内容；中 6；低 5）。V7 执行位结论被平台轴动摇，转 V9 走 ubuntu CI 实证。建议整改序见报告 §3，待确认后按批 TDD 开工。

### Fixed — 第四轮批次①（回滚失败分支 + 正则 ReDoS，报告 F1–F4）

登记依据见 `docs/ROUND4-INCREMENTAL-CORRECTNESS-REVIEW.md`；四条均为第三轮批次④新代码自身引入，逐条先见 RED 再修。

- **钩子正则 ReDoS**（F1）：L6 的 `[^,)]+` / `[^}]|\}(?!\})` 内容类放行同类括号，病态文件呈 O(n²)——实测 280KB `->sendRequest(` 串 42.1s、100KB 连排 `{{` 61.5s，每次 Edit 的钩子与 `--scan` 都会被卡死。内容类改为排除 `(`/`{`（锚点回溯被同类括号截断为 O(锚距)），新增 1s 预算计时守卫；L6 正负例零回归。
- **rename 失败反毁在用 bundle**（F2）：`bundle_touched` 曾在改名备份之前置位，Windows 下另一进程 cwd 位于 `.drogon-plugin/`（WinError 32 常态）时回滚把根本没动过的旧 bundle 整个删掉。现在改名成功才记账，改名失败 root 原封不动。
- **恢复失败销毁唯一备份**（F3）：回滚收尾的无条件清理恰好只在"恢复失败"路径到达——把最后一份旧 bundle 也删了。现在恢复失败保留备份并打印路径告警；bundle 与技能目录统一走 `renames` 还原清单，成功才删备份。
- **技能换页失败丢用户内容 + 半成品孤儿**（F4）：同名 `drogon-*` 目录此前先 `rmtree` 无备份、copytree 半途失败的目录不在回滚清单。现在 dest 先记账再落盘（半成品可清）、旧目录改名备份（失败还原、成功才删），整体成功前备份绝不销毁。
- 实现注记：bundle 根只进失败期清理清单，不入安装戳 `files`（账本语义不变，有测试锁定）。

### Fixed — 第三轮评审批次④（npm 互操作 / 钩子规则 / CLI 健壮性）

登记依据见 `docs/ROUND3-SPEC-HOST-PLATFORM-CORRECTNESS-REVIEW.md` §6 批次④（L1–L6、M4′、N3–N5）。

- **npm↔PyPI 互操作残留**（L1）：PyPI CLI 写的项目根 v3 安装戳 `.drogon-plugin-install.json` 此前 npm `uninstall` 不识别、永久残留。现纯 bundle 宿主（claude/zcode）安装由 npm 卸载一并清除；混合宿主保留记录（账本原样不改写）并提示用 PyPI CLI 收尾（正向对照测试锁"不误删他人账本"，评审后补真混合场景 `--host claude,agents`）。
- **npm `--target` 缺值静默按 cwd 执行**（L2）：typo 即操作错目录。现缺值/空串/取值形似选项 → 用法错误退出码 2，与 PyPI argparse 对齐。
- **`--scan` 符号链接逃逸**（L4）：项目内指向工作区外的文件符号链接绕过顶层 realpath 预检被读取。现逐文件复核（`_escapes_workspace`），出界即跳过；工作区内链接照扫（对照测试同时断言真身与链接均被扫，修正此前会在 ubuntu CI 必红的断言）。
- **钩子规则缺口**（L6）：CPP.007 漏同步重载 `sendRequest(req, timeoutVar)`——含裸名 `timeout`/`TIMEOUT`（评审补漏）与数字/十六进制字面量；CSP.001 漏跨行书写的 `{{ }}`。均已补齐，异步重载（lambda 二参、三参 `(req, cb, timeout)`）与合法跨行 `[[ ]]` 负例锁死误报面。
- **残缺包静默绿灯**（M4′）：两 CLI 的"随包技能枚举为 0 时非空即过"降级删除——expected==0 本身即包残缺，bundle/技能宿主的计数校验现显式失败并给"(包残缺)"诊断（纯指令文件宿主无技能产物可校验，不在此列）。
- **含用户追加内容的指令文件被整删**（L3）：`full` 归属文件卸载前现检测标记段之外的实质内容：有则只剥标记段 + 保留文件 + 告警；纯插件产物仍整删不留空壳。文件不可读/非 UTF-8（如用户转了编码）按"有内容"保守保留，不再 UnicodeDecodeError 崩溃。
- **install 半途失败留孤儿文件**（L5）：宿主循环纳入回滚——磁盘/权限类失败与 Ctrl+C 中断（退出码 130）均清除本次写入（技能目录/规则文件/半成品 bundle/本次指令文件动作，含 marker 追加段剥回），安装戳不更新，用户原有文件不触碰。评审补漏：重装 bundle 宿主时旧 `.drogon-plugin/` 改为改名备份，失败原样恢复（此前先 rmtree、失败即不可回退）。

### Changed — 第三轮批次④

- **Qoder / CodeBuddy 补投官方技能通道**（N4/N5，安装器增强）：`--host qoder` 现同时落 `.qoder/skills/`、`--host codebuddy` 落 `.codebuddy/skills/`（指令文件通道不变，加法增强）。两宿主规范不开源，通道效果待真机核验，README 已标注。N3 核实：payload 层（posttooluse.py 工具名白名单）已由批次①黑名单改法闭环；hooks.json matcher 仍不含 `NotebookEdit`——该工具只作用于 `.ipynb`，扫描器不处理此扩展名，无实际扫描损失，仅登记。

### Security — 第三轮批次④ L7 残项

- **workflow action 全量 SHA 固定**：`ci.yml` / `publish.yml` 的 10 处 `uses:` 从可变 tag/分支引用改为 40 位 commit SHA + 版本注释（checkout v4.4.0 / setup-python v5.6.0 / setup-node v4.4.0 / pypa publish v1.14.2（release/v1 HEAD @2026-09）/ action-gh-release v2.6.2，均经 `commits/<tag>` API 剥取核验）。tag 可被重指向或随仓库所有权转移，未固定的 `uses:` 让持 PyPI/npm 凭证的 publish 作业跑在不可控代码上。新增守卫测试 `tests/test_ci_pinning.py`（未固定即红；SHA 行缺版本注释即红，防升级时无从比对）。主版本刻意不升（checkout v7 / setup-python v7 等为独立变更，另轮评估）。


### Fixed — Codex 宿主命令名（V6 真机核实发现）

- README（中英）与 `--host codex` 安装提示曾写 `codex plugin install drogon@…`——codex-cli 0.156.1 不存在 `plugin install` 子命令（安装为 `plugin add`，真机 `--help` 全量核对），用户照抄必失败。三处更正并加漂移守卫测试；卸载须 `plugin remove <name>@<marketplace>` 也一并记入 §7。

### Docs — 真机核实回填（V6/V7/V8，第三轮报告 §7 补录）

- V6 证实：Codex 本地 marketplace `source.path:"./"` 以 marketplace 根解析，`plugin add` 走通；安装语义为工作区整树快照复制（脏文件会入缓存，文档建议干净 checkout）。V7 渠道分析结案（ubuntu CI + git 100755 + copy2 保位）。V8 量化：session-start 注入 5146 字符/1571 CJK ≈2465 token，恰在宿主 ~2500 阈值边缘，降级行为待登录会话顺手观察，N4/N5 桌面通道维持"待真机核验"。

## [0.4.0] - 2026-09-24

仓库专业化改造。诊断报告见 `docs/PROFESSIONALIZATION-REVIEW.md`,技能作者手册见 `docs/SKILL-AUTHORING.md`。

### Fixed — 第三轮评审整改（插件规范性 / 宿主兼容性 / 平台兼容性 / 功能正确性）

评审记录与依据见 `docs/ROUND3-SPEC-HOST-PLATFORM-CORRECTNESS-REVIEW.md`（R1–R10、P1/P2、N3–N7）。

- **Codex 上 PostToolUse 扫描必然空转**（R3）：Codex 的 canonical 工具名是 `apply_patch`（`Write`/`Edit` 只是 matcher 别名），payload 无 `file_path`。工具名**白名单改黑名单**（`NON_FILE_TOOLS`），并新增 `apply_patch` 补丁解析——按 `*** Update/Add File:` 头逐文件抽取 `+` 新增行扫描；`hooks.json` 的 PostToolUse matcher 补 `apply_patch`。
- **SessionStart matcher 漏 `fork`**（R2）：来源集合现为 `startup/resume/clear/compact/fork`；matcher 补全，测试与门禁由"子串含 resume"的弱断言升级为**集合覆盖断言**。
- **Windows stdin 编码崩溃**（P1）：钩子负载是 UTF-8 JSON，stdin 走 locale 编码时非法字节让 `json.load` 抛 `UnicodeDecodeError` → traceback + 退出码 1。`_utf8_stdio()` 现同时以 `utf-8+replace` 重配置 stdin（降级不丢扫描），stdin 异常捕获放宽为 `ValueError`。
- **畸形 stdin traceback 逃逸**（R5）：`tool_input` 非 dict / `edits` 为字符串数组不再崩溃；钩子分支整体 try 兜底，违约的"never blocks"契约补齐。
- **`upgrade` 破坏安装契约**（R4）：旧实现无条件 `force_agents=True` 且按 `ALL_HOSTS` 重装——给用户只装过部分宿主的项目凭空落下其余宿主产物，并把标记段强推进用户自有 `AGENTS.md`。新语义：范围 = 安装戳中已安装宿主（`--host` 可显式覆盖），marker 追加为显式 opt-in（`--force-agents`），无安装戳退化为全量安装。
- **CFG 规则对 YAML 整体漏报**（R6）：三条配置规则原要求双引号 JSON 键，`config.yaml` 的 `password:`/`username:`/`ssl: "true"` 全部漏检；改为 JSON/YAML 双形态模式（`(?<![\w."])` 边界防 `db_password` 类误报）。
- **技能模板 API 错误**（R7）：`drogon-gen-orm-crud` batch_insert 模板在无循环线程上调 `getEventLoopOfCurrentThread()->queueInLoop(…)`（trantor 文档明示返回 nullptr，必崩）→ 改为进线程前捕获 `req->getLoop()`；`drogon-gen-coroutine-handler` 的 `forwardCoro(req, host, port)`（第三参实为 timeout 非端口）→ 改 `forwardCoro(req, "host:port")`。新增技能文档**已知错误模式内容门禁**防回归。
- **marketplace 本地 source 形态**（R1）：`.claude-plugin/marketplace.json` 的 `"source": "."` 违反官方硬约束"Local plugin sources must start with `./`" → 改 `"./"`，并进门禁。
- **Trae 规则落点证伪**（R10）：官方规则为 `.trae/rules/*.md`、文档零处 `.mdc`，旧产物是宿主不读的 inert 文件；Trae 改走 `.trae/skills` + `AGENTS.md` 双通道，旧 `.mdc` 进无戳兜底清扫清单。
- **npm 分发丢可执行位**（P2）：`copyFileSync` 不携带源 mode，Linux/macOS 落地后钩子脚本无 x 位 → 钩子静默失效；`copyAssets` 后对 4 个钩子文件显式 `chmodSync(0o755)`。
- **py3.9 矩阵装不上依赖**（CI 回归）：`pytest==9.1.1` 要求 Python≥3.10，ubuntu py3.9 作业 `No matching distribution found`。`requirements-dev.txt` 改为环境标记双轨锁定：`pytest==9.1.1; python_version >= "3.10"` / `pytest==8.4.2; python_version < "3.10"`（8.4.x 是支持 3.9 的末代系列；测试套件仅用 mark/skip/main 等长期 API，双轨行为一致）。
- **Publish 预门禁用未生成的资产**（v0.4.0 首发失败）：门禁步骤直接对 gitignored 的打包资产目录跑 `sync-assets.py --check`，全新检出下必报"资产目录缺失"。现先经两个同步器生成再 `--check` 断言（顺序与 ci.yml validate-plugin 一致）；失败发生在 PyPI/npm 发布之前，无任何产物上线。

### Added — 第三轮

- 一致性门禁 **12 → 14 项**：新增「本地 marketplace source 以 ./ 开头」「npm 钩子保留可执行位」；「SessionStart matcher」检查升级为全来源集合覆盖。
- 回归测试净增 ~20 例：apply_patch 补丁扫描（正/反）、未知编辑工具被扫、非文件工具黑名单静默、畸形 payload 四形态、非法字节 stdin 优雅降级且仍出告警、YAML CFG 正/负例与端到端、matcher 集合断言 ×2、upgrade 范围/幂等/不触碰用户文件/显式 `--host --force-agents`、Trae 新落点装-卸互逆、marketplace `./`、技能文档错误 API 模式守卫、npm 钩子 x 位（POSIX）。

### Fixed — 第二轮评审整改（规范符合性 / 功能正确性 / 多宿主兼容性）

评审记录与依据见 `docs/SPEC-CORRECTNESS-COMPAT-REVIEW.md`。

- **按宿主卸载失效**：`_uninstall_hosts` 由 if-链改为 **kind→动作显式映射**并补齐 `bundle` 分支 —— `uninstall --host claude|zcode` 从"静默空操作"变为真正删除 `.drogon-plugin/`；bundle 按组处理（`_expand_bundle_group`），消除安装戳残留。
- **按宿主卸载误删共享指令文件**：引入引用计数，仅当**无其它已安装宿主**仍引用时才整份删除 `AGENTS.md`（此前 `install --host codex` 后 `uninstall --host qoder` 会把 codex 仍在用的文件整份删掉）。
- **共享技能目录缺保护**（对抗性复核发现）：`copilot` 与 `agents` 共用 `.agents/skills`，卸载其一不再清空另一个仍在用的技能目录。
- **文件名子串误判**：`file_category` 移除裸子串判定，改为路径段 + 文件名精确匹配（`latest.cc` / `contest.cc` 不再被判为测试文件、不再套用 TEST 规则集产生误报）；同时保留 CamelCase 识别（`MyTestSuite.cc` / `FooTestHelper.cc`）。
- **标记段半损坏 / 记录过期**：进入替换分支的判据改为**成对标记段**（不再仅看 begin 是否存在），新增孤立标记清理；剥离标记段后同步清掉安装记录，不再残留安装戳。
- **`rmtree` 未判目录**：删技能目录前先判 `is_dir()`（同名文件不再抛错）。
- **SessionStart 漏 `resume`**：matcher 补为 `startup|resume|clear|compact`（会话恢复时规则现在会注入）；`hooks.json` 增加规范允许的顶层 `description`。
- **规则注入的 JSON 转义不全**：`session-start` 用 `tr` 剔除 C0 控制字符（保留 `\t`/`\n`/`\r`），并对 `tr` 失败显式降级为 `exit 0`（不违反 SessionStart 必须成功退出的约定）。
- **`--scan --format` 缺取值崩溃**：改为用法提示 + 退出码 2，并校验取值合法性。
- **`--format json` 错误路径无 JSON**：新增 `error` 字段的错误输出（纯增量，`findings`/`total` 语义不变），CLI 与独立扫描器同步实现。
- **npm 回退整仓复制**：`findAssets()` 回退源码树时只复制受管条目（`MANAGED_ENTRIES`），不再把 `.git` / `node_modules` / `tests` 拖进用户项目，并显式告警。
- **无扩展名钩子脚本未固定 LF**（对抗性复核发现）：`hooks/session-start` 与 `hooks/post-tool-use` 不被 `*.sh` / `*.py` 规则覆盖（`git ls-files --eol` 显示 `attr/` 为空），Windows 在 `core.autocrlf=true`（Git for Windows 默认）下克隆会得到 CRLF，bash 会把 `\r` 当成命令的一部分 → **会话规则注入与编辑后扫描静默失效**。已在 `.gitattributes` 显式声明 `eol=lf`，并加门禁与磁盘字节守护。

### Added — 第二轮

- 一致性门禁 **7 → 12 项**：新增「SessionStart matcher 覆盖 resume」「无扩展名钩子脚本固定 LF」「宿主类型均有卸载动作」「规则文件无控制字符」「npm 受管条目与同步器等价」。
- `docs/SPEC-CORRECTNESS-COMPAT-REVIEW.md`：三路评审记录，含**被官方文档反证、因此不予整改的推测项**（Codex `interface` 必填字段、`hooks` 字段被 validator 拒绝等）与**需真机核实清单**。
- 回归测试净增 24 例：10 个宿主逐宿主"装-卸零残留"参数化、共享指令文件保护、共享技能目录保护、标记段半损坏修复、marker 路径零残留、`file_category` 子串反例与 CamelCase 正例、`--format` 缺值/非法值、JSON 错误路径、SessionStart matcher、`session-start` 控制字符、钩子脚本 LF 磁盘守护与 `.gitattributes` 声明守护。

### Added

- `scripts/plugin-capabilities.json`:两个 CLI 的**能力契约事实源**(pypi/npm 命令集合 + npm 已知缺口声明),能力差异从"CHANGELOG 散文"变为机器可校验的事实。
- `scripts/check-consistency.py`:**跨产物一致性门禁**(7 项)——README 计数与技能覆盖、双语 README 对齐、双资产同步器常量等价、CLI 能力契约、无硬编码技能数、钩子规则 ID 唯一且非空。CI 与 pytest 共用同一实现(`run_checks()`)。
- `requirements-dev.txt`:固定版本的开发/CI 依赖。此前 CI 用裸 `pip install pytest` / `pip install build`,上游大版本变更会直接改变 CI 行为。
- `docs/SKILL-AUTHORING.md`:技能作者手册(字段白名单、触发词写法、code-guide 结构契约、四处双向同步清单、钩子规则新增流程、`--scan` 契约)。
- `docs/PROFESSIONALIZATION-REVIEW.md`:专业化体检报告(量化基线 + A/B/C/D 差距清单 + 加权优先级 + 验收口径 + 工具链选型建议,仅建议不引入)。
- **钩子规则级正反例契约**:`tests/test_posttooluse.py` 要求**每条规则**都有 1 正例 + 1 反例(此前 8 条规则无反例 = 误报无守护)。
- **`verify` 资产漂移检测**:安装时记录受管文件 SHA-256 清单,`verify` 报告"被改动 / 缺失 / 多余";旧版安装(无清单)优雅跳过,向后兼容。PyPI 与 npm 两侧均已实现并有测试。
- npm CLI `--capabilities` 机器可读能力声明;`test_npm_cli_install_verify_uninstall` 端到端回归测试(补上"只跑 Python 侧断言"的盲区)。

### Changed

- **技能数量收敛为单一事实源**:一律由 `skills/` 目录**实枚举**派生,消除 7 处常量 + 34 处文案硬编码(CLI×2、生成器、冒烟脚本×2、测试、CI、README×4)。`AGENTS.md` / `GEMINI.md` / Codex 清单中的数量改由生成器写入。
- **22 个 `SKILL.md` frontmatter 合规化**:移除**不被 Agent Skills 规范允许**的 `version` 字段(规范路径下是硬失败而非忽略),改用白名单内的 `license: MIT`;`description` 统一为"需要……时，…"触发式写法。此举同时根除 `0.1.0`×11 / `0.2.0`×11 的版本漂移(该字段无任何测试引用,属纯负债)。
- **22 个 `references/code-guide.md` 章节统一**:「禁止模式清单」标题归一(16 处重命名 + 6 处补写内容),并新增结构契约(≥70 行、必须含该章节与模板块)。此前 7 个 `SKILL.md` 声明含"禁止模式清单"而实际没有该章节。
- **钩子规则库结构化**:裸元组 → `Rule(rule_id, severity, pattern, message, guide, flags)`;`--scan` 的 JSON 输出为**向后兼容超集**(`file` / `violations` / `total` 的名字与语义不变,仅新增 `rules[]`);人读输出带规则编号。
- **`CPP.009` 精度提升**:Advice 注册检测收窄为"handler 体内注册"(形参含 `HttpRequestPtr`/`HttpResponsePtr` 的函数体),`main()` 中的合法注册不再误报;代价是类型别名/超长形参列表等场景漏报——属**有意的精度优先取舍**,已在手册中写明。
- **CSP 规则补齐 `re.IGNORECASE`**:让"注释已声明但代码未生效"的大小写不敏感匹配真正生效,并补大小写变体反例。
- **`CONTRIBUTING.md` 重写**:修正过期的"三处版本号"清单(实际由 `VERSION` + 生成器统一维护 7 处),补技能作者手册入口与"与 CI 等价"的本地验证命令。
- CI:`setup-python` 开启 `cache: pip` 并改用 `pip install -r requirements-dev.txt`;新增跨产物门禁步骤与 npm 能力声明步骤;技能数断言由字面量 `22` 改为下限哨兵(真实数量由目录实枚举)。
- 测试:结构测试新增 frontmatter 白名单、触发式描述、code-guide 章节契约断言;新增能力契约与漂移检测断言;`test_hosts.py` 移除死代码占位与重复调用;`test_hooks.py` 补 `pytest.main` 入口(此前直接运行会静默"通过")。

### Fixed

- **npm CLI `install` 抛 `ReferenceError`**(本轮引入并已修复):移除 `EXPECTED_SKILLS` 常量后日志行仍在引用它,导致 `install` 必然失败。已改为 `bundledSkillCount()`,并在一致性门禁中补入**正向断言**(要求两个 CLI 必须存在实枚举入口),堵住"只查字面量、反而放过删常量"的反向盲区。
- `src/drogon_plugin/cli.py`:`_EXPECTED_HOOK_EVENTS` 由死常量变为实际用于校验 `hooks/hooks.json` 事件数;`verify` 补上 `CLAUDE.md` 存在性与 hooks 事件数校验(此前仅 npm 侧校验)。
- `tests/test_structure.py`:code-guide 的 `>= 40` 行阈值形同虚设(实际最薄 78 行)→ 提高阈值并与章节契约配合生效。
- `tests/test_posttooluse.py`:docstring 声称"每条模式都有正反例"与实现不符 → 现由规则级契约真正强制。
- `scripts/sync-assets.mjs`:移除 `typeof ok === 'string'` 冗余分支(`check()` 只返回 boolean)。
- `scripts/check-consistency.py`:双语 README 对齐检查改用精确的技能表格行匹配(避免宿主表格含 `drogon-claude-plugin` 造成误计),并新增"主 README 必须给出完整技能表"断言以防表格被整体删除后的假绿。
- **`__pycache__` 污染随包资产**:`cmd_scan` 用 importlib 动态加载随包扫描器时会写入字节码缓存,把 `__pycache__` 留在 `drogon_plugin_assets/hooks/` 里(`verify` 报"未受管文件"、`sync-assets --check` 报不一致)。已在 `cmd_scan` 与 `check-consistency.py` 中设 `sys.dont_write_bytecode = True` 从源头消除——该问题正是本轮新增的"目标侧不得混入中间产物"检查发现的。
- ci.yml:validate-plugin 在 pytest 前先运行 `sync-assets.py` 生成 `drogon_plugin_assets/`(该目录 gitignore,test_hosts.py 依赖其存在;此前该测试从未在 CI 真正执行过,一直被上游 Unicode 崩溃掩盖)。

## [0.3.1] - 2026-09-21

CI/发布修复版本。0.3.0 的 publish.yml 存在 YAML 解析错误,发布从未实际执行;且 `0.3.0` 文件名在 PyPI 曾被上传后删除而永久禁用复用,故以 0.3.1 发布。

### Fixed

- **publish.yml 解析错误**:heredoc 内 Python 代码顶格书写,提前终止了 `run: |` 块标量,workflow 整体解析失败(publish run 零 job 即失败)。改为纯 bash 断言 `tag == VERSION`,全部清单版本一致性复用 `gen-host-artifacts.py --check`(单一事实源,覆盖面更全);`setup-python` 移至断言之前,不再依赖 runner 预装 python3。
- **Windows cp1252 UnicodeEncodeError**:Windows runner 管道 stdout 默认 cp1252,print `✅`/中文 抛异常,validate-plugin 与 CLI smoke 两个 job 均失败:
  - ci.yml / publish.yml 顶层 `env.PYTHONUTF8: 1`;
  - CLI / scripts / hook 各入口将 stdout/stderr reconfigure 为 UTF-8(同步保护 Windows 终端与管道场景下的最终用户);
  - dev-smoke-test.py 对子进程输出显式按 UTF-8 解码。

## [0.3.0] - 2026-09-21

多宿主版本:Codex / Cursor / VS Code (Copilot) / Gemini CLI / Qoder / CodeBuddy / Trae / 通用 `.agents` 接入(方案与两轮对抗性评审见 `docs/INTEGRATION-PLAN-v0.3.0.md`、`docs/INTEGRATION-REVIEW-v0.3.0.md`;全部宿主落点依据官方文档实读)。

### Added

- **仓库级宿主产物**(由 `scripts/gen-host-artifacts.py` 从单一事实源生成,`VERSION` 文件为版本唯一来源):
  - `AGENTS.md` / `GEMINI.md`:CLAUDE.md 去宿主专有内容的中立规则层;
  - `.codex-plugin/plugin.json` + `.agents/plugins/marketplace.json`(Codex 原生格式,policy 三件套):`codex plugin marketplace add voidvec/drogon-claude-plugin` 即装;
  - `gemini-extension.json`:`gemini extensions install <repo>` 即装(skills 自动发现 + GEMINI.md 上下文)。
- **CLI v3(PyPI,参考实现)**:
  - `install --host <claude|zcode|codex|cursor|copilot|agents|gemini|qoder|codebuddy|trae|all>`,`all` 含互斥规则(有专有清单的宿主不重复落 `.agents/skills`);
  - **指令文件三态保护**:AGENTS.md/GEMINI.md/CODEBUDDY.md 已存在时默认跳过并打印合并指引,`--force-agents` 才追加标记段,卸载只删标记段;
  - `scan [--format json] [--strict] [路径...]`:无钩子宿主 / CI 违规扫描(进程内执行,路径限定项目内);
  - `hosts` 子命令;`verify` 逐宿主报告;`uninstall --host` 按宿主清理;安装戳 `.drogon-plugin-install.json` 记录全部落点。
- **posttooluse.py `--scan` 模式**:独立扫描器(文件/目录参数、human/json 输出、`--strict` 退出码、cwd 边界护栏)。
- **测试**:新增 `tests/test_hosts.py`(18 例:生成器产物、Codex policy 字段、三态保护、互斥落盘、per-host 卸载、scan 契约、九处清单版本一致性),套件 47 例全绿。
- **CI/发布**:publish.yml 断言 tag == VERSION == 全部清单版本 + 宿主产物最新;ci.yml 增加生成器 `--check`。

### Changed

- sync-assets:发行资产纳入 AGENTS.md/GEMINI.md/gemini-extension.json/.codex-plugin;`.agents/`(Codex 市场发现入口)不入资产。

### Known limitations(如实声明)

- npm CLI 保持 v0.2 行为(bundle 安装/校验/卸载,与 0.3.0 资产完全兼容):多宿主 `--host` 与 `scan` 暂仅 PyPI CLI 提供(安全扫描器对 Node 侧动态路径子进程模式的持续误报,按风险权衡推迟;行为差异已在 README 标注)。
- 行为性验证(各宿主真实会话中技能触发)为一次性人工步骤,清单见评审文档 §Phase C;结构性验证已自动化入 CI。
- Codex 对本仓库 legacy `.claude-plugin/marketplace.json` 的兼容度、Cursor hooks 事件模型为待实测项(不阻塞使用;`.agents/plugins/marketplace.json` 为 Codex 主路径)。

## [0.2.0] - 2026-09-20

生产级跨平台与双宿主版本：Windows / Linux / macOS 三平台安装-升级-卸载全链路，Claude Code 与 ZCode 双宿主，技能层补齐官方文档全部功能域。

### Added — 跨平台与双宿主（P0）

- **ZCode 宿主支持**：新增 `.zcode-plugin/plugin.json`（与 `.claude-plugin` 同步），随包分发；ZCode 直接兼容标准 Claude 插件格式。
- **跨平台钩子架构**（替换 v0.1.x 裸调 `python` 的方案——该方案在 Ubuntu 24.04+（无 `python` 命令）和多数 Windows 环境下静默失效）：
  - `hooks/run-hook.cmd`：多语言启动器（superpowers 插件验证过的模式），Windows 经批处理段定位 Git Bash，Unix 经 bash ENOEXEC 回退直接执行；
  - `hooks/session-start`：**纯 shell** 规则注入，零解释器依赖；
  - `hooks/post-tool-use`：Python 3 探测链（`DROGON_PLUGIN_PYTHON` → `python3` → `python` → `py`，含版本校验），缺失时静默降级；
  - `hooks.json` 改为 `shell: "bash"` + run-hook.cmd 分发，双宿主字段兼容。
- **CLI 安装器 v2**（PyPI + npm 同步）：
  - 新增 `upgrade` 子命令（版本比对 + v0.1.x 根目录布局自动迁移）；
  - 安装布局改为自包含 `.drogon-plugin/` 子目录，**不再覆盖项目根的 `CLAUDE.md` 等自有文件**；
  - 卸载/迁移逐项归属校验（安装戳 + 内容签名），项目自有文件绝不误删；拒绝在文件系统根/用户主目录操作；
  - 安装后打印 Claude Code 与 ZCode 双宿主启用指引。
- **测试体系**（`tests/`，27 个用例）：违规扫描器逐条正例/反例 fixture（含 v0.1.0 误报回归：`cb`/`cbPtr` 命名自由、`isDone()`/`task.done` 大小写豁免）、结构校验（技能清单/frontmatter/路由表/四处版本一致性/钩子文件）、钩子端到端（Windows 显式定位 Git Bash，规避 WSL bash 路径不可见问题）。
- **CI 三平台矩阵**：validate-plugin 与 smoke-cli 均跑 ubuntu / macos / windows，含 SessionStart 钩子端到端冒烟。
- **publish.yml 版本一致性断言**：tag 名与四处版本号不符即失败（防复发 v0.1.2 发布事故）。

### Added — 技能层覆盖补齐（17 → 22 个）

新增 5 个技能，全部对照 drogon v1.9.13 源码逐 API 核对（两个真实生产项目验证的高价值缺口）：

- `drogon-gen-orm-model`：`drogon_ctl create model` 工作流——真实参数（`--table=`/`-f`/`-o`/`--clear-output`，注意 `-a`/`--r`/`--restful` 等旧文档参数**在 v1.9.13 不存在**，全库/关系/restful 均走 model.json）、生成物 DO-NOT-EDIT 约定、CMake OBJECT library 接入、MSVC/C++20 codecvt shim（force-include 方案）；
- `drogon-gen-rate-limiter`：Hodor 插件全字段（源码核对，如 `trust_ips` 而非报错文案里的 "trusted_ips"；`user_capacity` 需 `setUserIdGetter` 否则静默失效）+ 自定义 429（authforge 模式）+ 编程式 `RateLimiter`/`SafeRateLimiter` + Redis 分布式；
- `drogon-gen-monitoring`：PromExporter + Counter/Gauge/Histogram（`increment()` 而非 `add()`；官方示例实为 `HttpCoroMiddleware` 挂载）+ 原子计数器补充模式；
- `drogon-gen-websocket`：真实宏名（`WS_PATH_LIST_BEGIN` 而非 `WS_PATH_BEGIN`）、三 handler 签名（消息为右值 `std::string&&`）、框架自动心跳、`send` 跨线程安全（trantor 内部 queueInLoop）、广播用 PubSubService 模式；
- `drogon-gen-stream`：流式上传三回调模型 + `newStreamResponse`/`newAsyncStreamResponse` 流式响应（HttpResponse.h 源码核对）+ 背压策略。

### Changed — 既有技能强化（对照源码修正多处文档性错误）

- `drogon-setup-config`（91→310 行）：HTTPS 监听全字段、静态文件 13 字段、`custom_config`+`getCustomConfig` 四种读取模式、`loadConfigJson`+.env 占位符替换（pay-plugin 模式）、多环境切换（authforge 模式）；标注 `enable_static_file_cache` **不存在**；
- `drogon-gen-redis-config`（54→188 行）：`execCommandAsync` 双回调模板、`%s`/`%b` 格式语义、订阅真实 API（`newSubscriber()`+`subscribe`，非 `subscribeAsync`）、失败回调异常实为 `RedisException`、协程、常用命令速查；
- `drogon-gen-cmake`（63→220 行）：`drogon_create_views` 位置参数真实签名、`ParseAndAddDrogonTests`（非 `drogon_discover_tests`）、drogon_ctl 模型 OBJECT 库接入、Conan 2 完整链、MSVC 专项（`/bigobj`、`/FI`、`/utf-8`）、目标名统一 `Drogon::Drogon`；
- `drogon-gen-plugin`（127→297 行）：六步生命周期时序、`shutdown()` 优雅排水骨架（EventLoopThread + promise 哨兵）、静态库 `ensureLinked` 对策、BeginningAdvice 分工清单；
- `drogon-gen-session-auth`（108→187 行）：Cookie 安全一节（`setHttpOnly` 默认 true、`kNone` 自动连带 Secure、`setPartitioned` 联动、禁手拼 Set-Cookie）；
- `drogon-gen-test`（125→283 行）：自定义 test main（`DROGON_TEST_MAIN` 宏实际不存在于 drogon_test.h，pay-plugin 的 define 是无效残留）、端口隔离（PAY_TEST_PORT 模式）、CMake POST_BUILD 接线；
- `CLAUDE.md`：路由表扩至 22 技能；A/B 组补充 `setExceptionHandler`、协程参数按值、`IOThreadStorage`、`EventLoopThread` 指引；新增"优先内建能力""生成代码不手改"通用纪律；新增安装/升级一节。

### Fixed

- `posttooluse.py`：`session->operator[]` 正则无法匹配 `sessionPtr` 等变量名（`\b` 误用）——已修复并有回归 fixture。

## [0.1.2] - 2026-08-28

- 文档与品牌：双语 README（en 默认）、npm 包 README、社区文件（CODE_OF_CONDUCT / SECURITY / ISSUE 模板）、清理本地路径泄露；CI 修复 smoke-cli 资产同步。

## [0.1.1] - 2026-08-27

- CLI 命令统一为 `drogon-claude-plugin`；wheel 资产打包修复（setuptools src layout 需显式 `package-data`）；资产同步过滤 `__pycache__`。

## [0.1.0] - 2026-08-27

首次公开发布。

- 17 个 drogon 开发技能（控制器 / ORM / 协程 / 中间件 / 插件 / 测试等）
- 精简路由 CLAUDE.md：顶层纪律 + Skill 路由表，详细知识下沉到各 skill 的 `references/code-guide.md`
- PostToolUse 钩子：编辑后自动扫描 drogon API 违规并告警
- PyPI / npm 双发行包（CLI 安装器）、GitHub Actions（ci.yml / publish.yml）

[Unreleased]: https://github.com/voidvec/drogon-skills/compare/v0.7.0...HEAD
[0.7.0]: https://github.com/voidvec/drogon-skills/compare/v0.6.0...v0.7.0
[0.6.0]: https://github.com/voidvec/drogon-skills/compare/v0.5.1...v0.6.0
[0.5.1]: https://github.com/voidvec/drogon-skills/compare/v0.5.0...v0.5.1
[0.5.0]: https://github.com/voidvec/drogon-skills/compare/v0.4.0...v0.5.0
[0.4.0]: https://github.com/voidvec/drogon-skills/compare/v0.3.1...v0.4.0
[0.3.1]: https://github.com/voidvec/drogon-skills/compare/v0.2.0...v0.3.1
[0.2.0]: https://github.com/voidvec/drogon-skills/compare/v0.1.2...v0.2.0
[0.1.2]: https://github.com/voidvec/drogon-skills/releases/tag/v0.1.2
[0.1.1]: https://github.com/voidvec/drogon-skills/releases/tag/v0.1.1
[0.1.0]: https://github.com/voidvec/drogon-skills/releases/tag/v0.1.0
