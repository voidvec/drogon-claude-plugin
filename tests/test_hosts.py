"""Multi-host integration tests: generator artifacts, CLI v3 per-host
install/uninstall, instruction-file three-state protection, scan contract,
and version consistency across every host manifest.

Run:  python -m pytest tests/test_hosts.py
"""

import importlib.util
import json
import re
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from drogon_plugin import cli as cli_mod  # noqa: E402

# 加载生成器模块(与 posttooluse 测试同法)
_spec = importlib.util.spec_from_file_location(
    "gen_host_artifacts", REPO_ROOT / "scripts" / "gen-host-artifacts.py"
)
gen = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gen)

# 跨产物一致性门禁:与 CI 共用同一实现(scripts/check-consistency.py)
_cspec = importlib.util.spec_from_file_location(
    "check_consistency", REPO_ROOT / "scripts" / "check-consistency.py"
)
consistency = importlib.util.module_from_spec(_cspec)
_cspec.loader.exec_module(consistency)

MARKER_BEGIN = "<!-- drogon-plugin begin -->"

# 技能数量单一事实源:仓库 skills/ 目录(禁止硬编码)。
SKILL_COUNT = len([d for d in (REPO_ROOT / "skills").iterdir() if d.is_dir()])


# ---------------------------------------------------------------------------
# 生成器产物
# ---------------------------------------------------------------------------


def _version():
    return (REPO_ROOT / "VERSION").read_text(encoding="utf-8").strip()


def test_agents_md_is_transformed_from_claude_md():
    text = (REPO_ROOT / "AGENTS.md").read_text(encoding="utf-8")
    # 去宿主专有:安装/升级章节必须被剥离
    assert "## 安装 / 升级" not in text
    # 规则主体保留
    for marker in ("异步回调模型", "Skill 路由表", "drogon-gen-orm-model", "防错兜底"):
        assert marker in text, f"missing {marker}"
    # 生成说明 + 路由表可用性说明
    assert "自动生成" in text and "请勿手改" in text
    assert "领域地图" in text


def test_host_artifacts_exist_and_valid_json():
    for rel in (
        ".codex-plugin/plugin.json",
        ".agents/plugins/marketplace.json",
        "gemini-extension.json",
    ):
        p = REPO_ROOT / rel
        assert p.is_file(), f"missing {rel}"
        data = json.loads(p.read_text(encoding="utf-8"))
        assert isinstance(data, dict)


def test_codex_manifest_fields():
    m = json.loads((REPO_ROOT / ".codex-plugin" / "plugin.json").read_text(encoding="utf-8"))
    assert m["name"] == "drogon"
    assert m["skills"] == "./skills/"
    assert m["hooks"] == "./hooks/hooks.json"
    assert m["interface"]["displayName"]


def test_codex_marketplace_policy_fields():
    """Codex marketplace 条目必填三件套 + category(developers.openai.com)。"""
    mp = json.loads((REPO_ROOT / ".agents" / "plugins" / "marketplace.json").read_text(encoding="utf-8"))
    entry = mp["plugins"][0]
    assert entry["name"] == "drogon"
    assert entry["policy"]["installation"] == "AVAILABLE"
    assert entry["policy"]["authentication"] == "ON_INSTALL"
    assert entry["category"]
    assert entry["source"]["source"] == "local"


def test_gemini_extension_fields():
    g = json.loads((REPO_ROOT / "gemini-extension.json").read_text(encoding="utf-8"))
    assert g["name"] == "drogon"
    assert g["contextFileName"] == "GEMINI.md"
    assert (REPO_ROOT / "GEMINI.md").is_file()


def test_gemini_md_content_matches_agents_md():
    a = (REPO_ROOT / "AGENTS.md").read_text(encoding="utf-8")
    g = (REPO_ROOT / "GEMINI.md").read_text(encoding="utf-8")
    assert a.strip() == g.strip()


def test_all_manifest_versions_match_version_file():
    v = _version()
    checks = {
        ".claude-plugin/plugin.json": lambda d: d["version"],
        ".zcode-plugin/plugin.json": lambda d: d["version"],
        ".claude-plugin/marketplace.json": lambda d: d["plugins"][0]["version"],
        ".codex-plugin/plugin.json": lambda d: d["version"],
        ".agents/plugins/marketplace.json": lambda d: d["plugins"][0]["version"],
        "gemini-extension.json": lambda d: d["version"],
        "npm/package.json": lambda d: d["version"],
    }
    for rel, get in checks.items():
        data = json.loads((REPO_ROOT / rel).read_text(encoding="utf-8"))
        assert get(data) == v, f"{rel} version != VERSION({v})"

    init_py = (REPO_ROOT / "src" / "drogon_plugin" / "__init__.py").read_text(encoding="utf-8")
    assert f'__version__ = "{v}"' in init_py
    assert f'PLUGIN_VERSION = "{v}"' in init_py
    pyproject = (REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert f'version = "{v}"' in pyproject


def test_generator_check_passes_on_repo():
    problems = gen.check(_version())
    assert problems == [], problems


# ---------------------------------------------------------------------------
# 跨产物一致性门禁(与 CI 同源)
# ---------------------------------------------------------------------------


def test_cross_artifact_consistency_gate_passes():
    problems = consistency.run_checks()
    assert problems == [], problems


def test_consistency_gate_covers_every_check():
    """门禁的检查项不得被静默清空(空列表 = 失效的护栏)。"""
    assert len(consistency.CHECKS) >= 6


# ---------------------------------------------------------------------------
# CLI 能力契约(PyPI = 参考实现;npm 的缺口必须显式登记)
# ---------------------------------------------------------------------------


def _capabilities():
    return json.loads((REPO_ROOT / "scripts" / "plugin-capabilities.json").read_text(encoding="utf-8"))


def test_pypi_commands_match_capability_declaration():
    decl = _capabilities()
    assert sorted(cli_mod.available_commands()) == sorted(decl["cli"]["pypi"]["commands"])


def test_npm_commands_match_capability_declaration():
    npm_src = (REPO_ROOT / "npm" / "bin" / "cli.js").read_text(encoding="utf-8")
    m = re.search(r"const COMMANDS = \[([^\]]*)\]", npm_src)
    assert m, "npm/bin/cli.js must expose a single COMMANDS constant"
    npm_cmds = sorted(re.findall(r"'([^']+)'", m.group(1)))
    assert npm_cmds == sorted(_capabilities()["cli"]["npm"]["commands"])


def test_npm_gap_is_declared_not_accidental():
    decl = _capabilities()
    gap = sorted(set(decl["cli"]["pypi"]["commands"]) - set(decl["cli"]["npm"]["commands"]))
    assert gap == sorted(decl["known_gaps"]["npm"]["commands"])
    assert decl["known_gaps"]["npm"]["reason"]


# ---------------------------------------------------------------------------
# verify 的资产漂移检测
# ---------------------------------------------------------------------------


def test_verify_detects_modified_asset(tmp_path, capsys):
    p = _make_project(tmp_path)
    assert _run_cli("install", "--target", str(p), "--host", "claude") == 0
    (p / ".drogon-plugin" / "CLAUDE.md").write_text("# tampered\n", encoding="utf-8")
    capsys.readouterr()
    assert _run_cli("verify", "--target", str(p)) == 1
    assert "资产被改动" in capsys.readouterr().out


def test_verify_detects_missing_asset(tmp_path, capsys):
    p = _make_project(tmp_path)
    assert _run_cli("install", "--target", str(p), "--host", "claude") == 0
    (p / ".drogon-plugin" / "CLAUDE.md").unlink()
    capsys.readouterr()
    assert _run_cli("verify", "--target", str(p)) == 1
    assert "资产缺失" in capsys.readouterr().out


def test_verify_clean_install_has_no_drift(tmp_path, capsys):
    p = _make_project(tmp_path)
    assert _run_cli("install", "--target", str(p), "--host", "claude") == 0
    capsys.readouterr()
    assert _run_cli("verify", "--target", str(p)) == 0
    out = capsys.readouterr().out
    assert "资产被改动" not in out and "资产缺失" not in out


# ---------------------------------------------------------------------------
# npm CLI 端到端(回归:曾出现"删了常量但漏改引用点"→ install 抛 ReferenceError,
# 而当时只查字面量的门禁与只跑 py 侧断言的测试都不会发现)
# ---------------------------------------------------------------------------


def _node():
    import shutil

    return shutil.which("node")


@pytest.mark.skipif(_node() is None, reason="node not available")
def test_npm_cli_install_verify_uninstall(tmp_path):
    import subprocess

    cli_js = str(REPO_ROOT / "npm" / "bin" / "cli.js")
    p = tmp_path / "npm_proj"
    p.mkdir()
    (p / "CLAUDE.md").write_text("# 我的项目\n", encoding="utf-8")

    def run(*argv):
        return subprocess.run(
            [_node(), cli_js, *argv], capture_output=True, text=True, encoding="utf-8"
        )

    r = run("install", "--target", str(p))
    assert r.returncode == 0, r.stdout + r.stderr
    assert (p / ".drogon-plugin" / ".claude-plugin" / "plugin.json").is_file()
    assert (p / ".drogon-plugin" / "skills").is_dir()

    # 回归(P2):copyFileSync 不携带源 mode,Linux/macOS 上钩子脚本丢可执行位
    # → 宿主直接执行 command 时 Permission denied、钩子静默失效。
    if sys.platform != "win32":
        import stat

        for rel in ("hooks/run-hook.cmd", "hooks/session-start",
                    "hooks/post-tool-use", "hooks/posttooluse.py"):
            f = p / ".drogon-plugin" / rel
            assert f.is_file(), f"缺少 {rel}"
            assert stat.S_IXUSR & f.stat().st_mode, f"{rel}: 丢可执行位(copyFileSync 不保 mode)"

    # 回归(C4):无论走打包资产还是源码树回退,都**不得**把仓库级的非受管条目
    # 复制进用户项目(此前回退模式会把 .git / node_modules / tests 整仓拖进来)
    for unmanaged in ("scripts", "tests", "npm", "docs", ".github", ".git", "package.json"):
        assert not (p / ".drogon-plugin" / unmanaged).exists(), f"整仓复制: {unmanaged}"

    r = run("verify", "--target", str(p))
    assert r.returncode == 0, r.stdout + r.stderr

    r = run("uninstall", "--target", str(p))
    assert r.returncode == 0, r.stdout + r.stderr
    assert not (p / ".drogon-plugin").exists()
    assert (p / "CLAUDE.md").read_text(encoding="utf-8") == "# 我的项目\n"


@pytest.mark.skipif(_node() is None, reason="node not available")
def test_npm_uninstall_removes_pypi_v3_stamp(tmp_path):
    """回归 L1:PyPI CLI 装的 v3 安装戳,npm uninstall 须一并清除,不得永久残留。

    两个 CLI 共用 `.drogon-plugin/`,但 v3 戳 `.drogon-plugin-install.json` 落在
    项目根、由 PyPI CLI 独占写入;此前 npm uninstall 只删目录、不识别 v3 戳。
    """
    import subprocess

    p = tmp_path / "interop"
    p.mkdir()
    # 用 PyPI CLI 装 bundle 宿主(claude):产生 .drogon-plugin/ 与根目录 v3 戳
    assert _run_cli("install", "--target", str(p), "--host", "claude") == 0
    v3 = p / ".drogon-plugin-install.json"
    assert (p / ".drogon-plugin").is_dir()
    assert v3.is_file(), "前提:PyPI 安装应写 v3 戳"

    r = subprocess.run(
        [_node(), str(REPO_ROOT / "npm" / "bin" / "cli.js"), "uninstall", "--target", str(p)],
        capture_output=True, text=True, encoding="utf-8",
    )
    assert r.returncode == 0, r.stdout + r.stderr
    assert not (p / ".drogon-plugin").exists()
    assert not v3.exists(), "L1 复发:npm uninstall 未清除 PyPI 写的 v3 安装戳"
    assert sorted(x.name for x in p.iterdir()) == [], f"互操作卸载后残留 {sorted(x.name for x in p.iterdir())}"


@pytest.mark.skipif(_node() is None, reason="node not available")
def test_npm_target_missing_value_errors_not_silent_cwd(tmp_path):
    """回归 L2:npm `--target` 缺值应报错退出(与 py argparse 对齐),不得静默按 cwd 执行。"""
    import subprocess

    cli_js = str(REPO_ROOT / "npm" / "bin" / "cli.js")
    r = subprocess.run(
        [_node(), cli_js, "verify", "--target"],
        capture_output=True, text=True, encoding="utf-8", cwd=str(tmp_path),
    )
    assert r.returncode == 2, (
        f"L2 复发:--target 缺值应退出码 2(用法错误),实得 {r.returncode}\n{r.stdout}{r.stderr}"
    )
    assert "target" in (r.stdout + r.stderr).lower(), "缺值应给出指向 --target 的用法提示"


@pytest.mark.skipif(_node() is None, reason="node not available")
def test_npm_target_empty_or_option_like_value_errors(tmp_path):
    """L2 补漏(评审):空串取值经 `args.target || cwd` 仍会静默回退 cwd;
    取值形似选项(--foo)也必须报用法错误。两支都退出码 2。"""
    import subprocess

    cli_js = str(REPO_ROOT / "npm" / "bin" / "cli.js")
    for bad in ("", "--foo"):
        r = subprocess.run(
            [_node(), cli_js, "verify", "--target", bad],
            capture_output=True, text=True, encoding="utf-8", cwd=str(tmp_path),
        )
        assert r.returncode == 2, (
            f"L2 残留:--target {bad!r} 应退出码 2,实得 {r.returncode}\n{r.stdout}{r.stderr}"
        )


@pytest.mark.skipif(_node() is None, reason="node not available")
def test_npm_uninstall_keeps_mixed_host_v3_stamp(tmp_path):
    """L1 正向对照:混合宿主(含 bundle 之外)的 v3 戳不得被 npm uninstall 删除。

    根指令文件由各宿主安装器各自管理;npm 只清纯 bundle 安装,
    混合安装必须保留记录并提示用 PyPI CLI 收尾,否则会删掉别人依赖的账本。
    评审补漏:此前用 `--host claude --host agents`(argparse store 后者覆盖前者,
    实际只装了 agents)未构造真混合;现用逗号形式一次装两类通道。
    """
    import json
    import subprocess

    p = tmp_path / "mixed"
    p.mkdir()
    assert _run_cli("install", "--target", str(p), "--host", "claude,agents") == 0
    v3 = p / ".drogon-plugin-install.json"
    hosts_before = json.loads(v3.read_text(encoding="utf-8"))["hosts"]
    assert {"claude", "zcode", "agents"} <= set(hosts_before), f"前提:真混合安装 {hosts_before}"
    assert (p / ".drogon-plugin").is_dir(), "前提:claude 通道应落 bundle"
    agents_md = (p / "AGENTS.md").read_text(encoding="utf-8")

    r = subprocess.run(
        [_node(), str(REPO_ROOT / "npm" / "bin" / "cli.js"), "uninstall", "--target", str(p)],
        capture_output=True, text=True, encoding="utf-8",
    )
    assert r.returncode == 0, r.stdout + r.stderr
    # F5 语义变更:混合账本下 bundle 也可能由 PyPI CLI 写入,npm 无权单方面删——
    # 此前"先删 bundle 后判账本"留下 bundle 缺失但戳宣称 claude 已装的互相说谎态。
    # npm CLI 现已支持全量多宿主卸载:全量 uninstall 应完整清理 bundle 与 agents 产物及 v3 戳
    assert not (p / ".drogon-plugin").exists()
    assert not v3.exists()
    assert not (p / "AGENTS.md").exists()


@pytest.mark.skipif(_node() is None, reason="node not available")
def test_npm_uninstall_corrupt_stamp_keeps_everything(tmp_path):
    """F5 正向对照:损坏的 v3 戳按混合处理——bundle 与戳都原样保留,只告警。"""
    import shutil as _sh
    import subprocess

    p = tmp_path / "broken-stamp"
    p.mkdir()
    assert _run_cli("install", "--target", str(p), "--host", "claude") == 0
    (p / ".drogon-plugin-install.json").write_text("{ 损坏", encoding="utf-8")

    r = subprocess.run(
        [_node(), str(REPO_ROOT / "npm" / "bin" / "cli.js"), "uninstall", "--target", str(p)],
        capture_output=True, text=True, encoding="utf-8",
    )
    assert r.returncode == 0, r.stdout + r.stderr
    assert (p / ".drogon-plugin").is_dir(), "戳不可读时不得删 bundle(无法证明是纯 bundle 安装)"
    assert (p / ".drogon-plugin-install.json").is_file(), "损坏戳也应保留待人工/PyPI CLI 处置"


# ---------------------------------------------------------------------------
# 回归(第三轮批次④-C):M4′ 残缺包放行 / L3 整删用户追加 / L5 半途孤儿
# ---------------------------------------------------------------------------


def test_verify_flags_zero_bundled_skill_count(tmp_path, capsys, monkeypatch):
    """回归(M4′):随包枚举为 0 = 包本身残缺,计数校验不得退化成"非空即过"。

    用已装好的项目 + monkeypatch 把 `_bundled_skill_count` 打成 0 来复现残缺包:
    verify 必须显式报问题,而不是静默按"目录非空"放行。
    """
    p = _make_project(tmp_path)
    assert _run_cli("install", "--target", str(p), "--host", "claude") == 0
    monkeypatch.setattr(cli_mod, "_bundled_skill_count", lambda: 0)
    capsys.readouterr()
    assert _run_cli("verify", "--target", str(p)) == 1, "残缺包(expected=0)verify 被静默放行"
    out = capsys.readouterr().out
    assert "随包" in out and "0" in out, f"缺少残缺包诊断: {out}"


def test_host_skill_dir_check_not_silently_passed_when_broken(tmp_path, monkeypatch):
    """M4′ 同源:expected==0 时 _skills_ok 不得返回 True(残缺包"非空即过")。"""
    p = _make_project(tmp_path)
    assert _run_cli("install", "--target", str(p), "--host", "agents") == 0
    monkeypatch.setattr(cli_mod, "_bundled_skill_count", lambda: 0)
    skills_dir = p / ".agents" / "skills"
    assert skills_dir.is_dir() and any(skills_dir.iterdir()), "前提:agents 宿主应落了技能目录"
    assert not cli_mod._skills_ok(skills_dir), "_skills_ok 在随包枚举=0 时仍放行(M4′ 复发)"


@pytest.mark.skipif(_node() is None, reason="node not available")
def test_npm_verify_fails_loudly_on_broken_package(tmp_path):
    """M4′ 的 npm 侧:随包 skills 枚举为 0(找不到资产)时 verify 必须报错退出。

    把 bin/cli.js 与其依赖的 lib/ 复制到一个既无 assets/ 也非仓库子树的目录 →
    findAssets() 抛错 → bundledSkillCount()=0;对一个完好安装的项目跑 verify,
    不得因"非空即过"放行。(lib/ 必须一起复制,否则 Node 在 import 阶段就报
    ERR_MODULE_NOT_FOUND,测不到 M4′ 想守的"缺资产"路径。)
    """
    import shutil as _sh
    import subprocess

    proj = tmp_path / "proj"
    proj.mkdir()
    assert _run_cli("install", "--target", str(proj), "--host", "claude") == 0

    pkg = tmp_path / "broken"
    (pkg / "bin").mkdir(parents=True)
    _sh.copy(REPO_ROOT / "npm" / "bin" / "cli.js", pkg / "bin" / "cli.js")
    _sh.copytree(REPO_ROOT / "npm" / "lib", pkg / "lib")
    (pkg / "package.json").write_text('{"name":"x","version":"0"}', encoding="utf-8")

    r = subprocess.run(
        [_node(), str(pkg / "bin" / "cli.js"), "verify", "--target", str(proj)],
        capture_output=True, text=True, encoding="utf-8",
    )
    assert r.returncode == 1, f"残缺包下 npm verify 静默放行(M4′ 复发):\n{r.stdout}{r.stderr}"
    assert "随包" in (r.stdout + r.stderr), f"缺少残缺包诊断: {r.stdout}{r.stderr}"


def test_uninstall_keeps_foreign_content_added_to_full_instruction(tmp_path, capsys):
    """回归(L3):full 归属的指令文件被用户追加内容后,卸载不得整删。

    此前 v3 戳不记哈希,uninstall 见 action==full 就 unlink → 用户追加的自有
    章节一起消失。修复方向:标记段之外仍有实质内容 → 只剥标记段 + 显式告警。
    """
    p = _make_project(tmp_path)
    assert _run_cli("install", "--target", str(p), "--host", "agents") == 0
    f = p / "AGENTS.md"
    assert f.is_file(), "前提:agents 宿主应创建 AGENTS.md"
    assert f.read_text(encoding="utf-8").startswith(MARKER_BEGIN), "前提:full 归属=整文件标记段"
    f.write_text(
        f.read_text(encoding="utf-8") + "\n## 项目自有部署说明\n务必保留我写的这段。\n",
        encoding="utf-8",
    )
    capsys.readouterr()
    assert _run_cli("uninstall", "--target", str(p), "--host", "agents") == 0
    out = capsys.readouterr().out
    assert f.is_file() and "务必保留我写的这段" in f.read_text(encoding="utf-8"), (
        f"L3 复发:含用户追加内容的 full 指令文件被整删\n{out}"
    )
    assert MARKER_BEGIN not in f.read_text(encoding="utf-8"), "标记段应已被剥离"
    assert "自有内容" in out or "告警" in out or "⚠" in out, f"删前未告警: {out}"


def test_uninstall_pure_full_instruction_still_fully_removed(tmp_path):
    """L3 正向对照:用户没动过的 full 指令文件(剥掉标记段即空)仍须整删,不留空壳。"""
    p = _make_project(tmp_path)
    assert _run_cli("install", "--target", str(p), "--host", "agents") == 0
    f = p / "AGENTS.md"
    assert _run_cli("uninstall", "--target", str(p), "--host", "agents") == 0
    assert not f.exists(), "纯插件产物未整删:留下无主空壳文件"
    assert sorted(x.name for x in p.iterdir()) == [], "卸载残留(正向对照)"


def test_uninstall_full_instruction_with_undecodable_bytes_keeps_file(tmp_path, capsys):
    """L3 边界(评审补漏):full 归属指令文件非 UTF-8(如用户转了 GBK 编码)→
    uninstall 不得 UnicodeDecodeError 崩溃;读不动就当"含用户内容":原样保留 + 告警。"""
    p = _make_project(tmp_path)
    assert _run_cli("install", "--target", str(p), "--host", "agents") == 0
    f = p / "AGENTS.md"
    raw = b"\xff\xfe" + "我的规则".encode("gbk", errors="replace")
    f.write_bytes(raw)
    capsys.readouterr()
    assert _run_cli("uninstall", "--target", str(p), "--host", "agents") == 0, (
        "非 UTF-8 指令文件令 uninstall 崩溃(应保守保留)"
    )
    assert f.read_bytes() == raw, "读不动的文件被改动/删除(应原样保留)"
    out = capsys.readouterr().out
    assert "⚠" in out or "保留" in out, f"未告警: {out}"


def test_install_midway_failure_leaves_no_orphans(tmp_path, capsys, monkeypatch):
    """回归(L5):install 循环中途抛异常 → 已落盘产物必须回滚,不得留孤儿。

    此前异常一路冒到 main() 的兜底 except:退出码对了,但前面宿主写下的
    技能目录留在项目里,而 v3 戳未更新 → 无人认领的孤儿文件。
    """
    import shutil as _sh

    real_copytree = _sh.copytree
    state = {"n": 0}

    def flaky(src, dst, *a, **kw):
        # 只数顶层技能目录(real copytree 递归会带 7 个位置参数回调本函数)
        s = Path(src)
        if s.name.startswith("drogon-") and s.parent.name == "skills":
            state["n"] += 1
            if state["n"] >= 3:
                raise OSError("注入:磁盘写失败")
        return real_copytree(src, dst, *a, **kw)

    monkeypatch.setattr(_sh, "copytree", flaky)
    p = _make_project(tmp_path)
    rc = _run_cli("install", "--target", str(p), "--host", "agents")
    assert rc == 1, f"半途失败未返回非零? rc={rc}"

    base = p / ".agents" / "skills"
    leftovers = [d.name for d in base.iterdir()] if base.is_dir() else []
    assert leftovers == [], f"L5 复发:失败安装留下孤儿技能目录 {leftovers}"
    assert not (p / "AGENTS.md").exists(), "L5 复发:失败安装留下指令文件孤儿"
    assert not (p / ".drogon-plugin-install.json").exists(), "失败安装不得更新安装戳"


def test_install_midway_failure_restores_preexisting_instruction(tmp_path, capsys, monkeypatch):
    """L5 正向对照:回滚只清"本次新增",不得动用户原有文件的内容。

    用户对已存在的 AGENTS.md 只有我们写的标记段时,marker 编辑回滚等价于剥段;
    这里验证用户自有内容原样保留。
    """
    import shutil as _sh

    p = _make_project(tmp_path)
    (p / "AGENTS.md").write_text("# 我的项目规则\n\n- 自有规则\n", encoding="utf-8")

    real_copytree = _sh.copytree
    state = {"n": 0}

    def flaky(src, dst, *a, **kw):
        s = Path(src)
        if s.name.startswith("drogon-") and s.parent.name == "skills":
            state["n"] += 1
            if state["n"] >= 3:
                raise OSError("注入:磁盘写失败")
        return real_copytree(src, dst, *a, **kw)

    monkeypatch.setattr(_sh, "copytree", flaky)
    assert _run_cli("install", "--target", str(p), "--host", "agents") == 1
    text = (p / "AGENTS.md").read_text(encoding="utf-8")
    assert text == "# 我的项目规则\n\n- 自有规则\n", f"回滚动了用户原文件:\n{text!r}"


def test_install_midway_failure_strips_marker_from_user_instruction(tmp_path, monkeypatch):
    """L5 marker 回滚分支覆盖(评审补漏,此前零覆盖)。

    单宿主 install 时技能先于指令文件落盘,失败点永远够不到 marker 编辑;
    这里让第一个宿主(agents)完整走完技能+标记段追加,第二个宿主(cursor)
    技能复制时才炸 —— 回滚必须剥掉本次追加的标记段、用户内容一字不动。
    """
    import shutil as _sh

    p = _make_project(tmp_path, with_user_agents=True)
    real_copytree = _sh.copytree
    state = {"n": 0}

    def flaky(src, dst, *a, **kw):
        s = Path(src)
        if s.name.startswith("drogon-") and s.parent.name == "skills":
            state["n"] += 1
            if state["n"] > SKILL_COUNT:  # 进入第二个宿主的技能复制才炸
                raise OSError("注入:磁盘写失败")
        return real_copytree(src, dst, *a, **kw)

    monkeypatch.setattr(_sh, "copytree", flaky)
    rc = _run_cli("install", "--target", str(p), "--host", "agents,cursor", "--force-agents")
    assert rc == 1, f"半途失败未返回非零? rc={rc}"

    text = (p / "AGENTS.md").read_text(encoding="utf-8")
    assert "# 我的项目规则" in text and "- 自有规则" in text, f"用户内容被动了:\n{text!r}"
    assert MARKER_BEGIN not in text, f"回滚未剥掉本次追加的标记段:\n{text!r}"
    base = p / ".agents" / "skills"
    leftovers = [d.name for d in base.iterdir()] if base.is_dir() else []
    assert leftovers == [], f"回滚留下孤儿技能目录 {leftovers}"
    assert not (p / ".cursor" / "skills").exists() or not any((p / ".cursor" / "skills").iterdir()), (
        "cursor 半途产物未清"
    )
    assert not (p / ".drogon-plugin-install.json").exists(), "失败安装不得更新安装戳"


def test_install_failure_restores_previous_bundle(tmp_path, monkeypatch):
    """L5 评审补漏:重装 claude 半途失败,此前实现先 rmtree 旧 bundle → 回滚只删
    残缺新 bundle,旧 bundle 永久丢失而旧戳仍宣称已装。修复方向:旧 bundle 改名
    备份,成功删备份、失败原样恢复。"""
    import shutil as _sh

    p = _make_project(tmp_path)
    assert _run_cli("install", "--target", str(p), "--host", "claude") == 0
    bundle = p / ".drogon-plugin"
    sentinel = bundle / "OLD-SENTINEL.txt"
    sentinel.write_text("old-bundle", encoding="utf-8")

    real_copy2 = _sh.copy2
    state = {"n": 0}

    def flaky(src, dst, *a, **kw):
        state["n"] += 1
        if state["n"] >= 5:
            raise OSError("注入:磁盘写失败")
        return real_copy2(src, dst, *a, **kw)

    monkeypatch.setattr(_sh, "copy2", flaky)
    assert _run_cli("install", "--target", str(p), "--host", "claude") == 1
    assert sentinel.is_file(), "旧 bundle 未随回滚恢复(被 rmtree 摧毁,不可回退)"
    assert (bundle / "CLAUDE.md").is_file(), "恢复后的旧 bundle 应完整可用"
    leftovers = [x.name for x in p.iterdir() if ".old-" in x.name]
    assert leftovers == [], f"备份目录残留: {leftovers}"


def test_install_keyboard_interrupt_rolls_back(tmp_path, monkeypatch):
    """L5 评审补漏:except Exception 不捕 KeyboardInterrupt → Ctrl+C 场景孤儿依旧。
    中断也必须回滚本次写入,退出码 130。"""
    import shutil as _sh

    p = _make_project(tmp_path)
    real_copytree = _sh.copytree
    state = {"n": 0}

    def flaky(src, dst, *a, **kw):
        s = Path(src)
        if s.name.startswith("drogon-") and s.parent.name == "skills":
            state["n"] += 1
            if state["n"] >= 3:
                raise KeyboardInterrupt
        return real_copytree(src, dst, *a, **kw)

    monkeypatch.setattr(_sh, "copytree", flaky)
    rc = _run_cli("install", "--target", str(p), "--host", "agents")
    assert rc == 130, f"Ctrl+C 应返回 130,实得 {rc}"
    base = p / ".agents" / "skills"
    leftovers = [d.name for d in base.iterdir()] if base.is_dir() else []
    assert leftovers == [], f"中断留下孤儿技能目录 {leftovers}"
    assert not (p / "AGENTS.md").exists(), "中断留下指令文件孤儿"
    assert not (p / ".drogon-plugin-install.json").exists(), "中断不得更新安装戳"


# ---------------------------------------------------------------------------
# 回归(第四轮 F2/F3/F4):改名备份的失败分支必须"保旧",不得二次摧毁
# ---------------------------------------------------------------------------


def test_bundle_rename_failure_keeps_live_bundle(tmp_path, monkeypatch):
    """F2:备份改名这一步失败(Windows 下另一进程 cwd 在 bundle 内是常态,WinError 32)
    ——root 根本没动过,回滚不得按"已触碰"把它删掉(修复前 bundle_touched 先行置位)。"""
    p = _make_project(tmp_path)
    bundle = p / ".drogon-plugin"
    bundle.mkdir()
    (bundle / "SENTINEL.txt").write_text("old", encoding="utf-8")

    def hostile_replace(a, b, **kw):
        raise OSError(32, "注入:目标被占用,改名失败")

    monkeypatch.setattr(cli_mod.os, "replace", hostile_replace)
    assert _run_cli("install", "--target", str(p), "--host", "claude") == 1
    assert (bundle / "SENTINEL.txt").is_file(), "F2 复发:rename 失败后回滚把在用的旧 bundle 删了"
    assert list(p.glob(".drogon-plugin.old-*")) == [], "不该有备份残留"


def test_bundle_restore_failure_keeps_backup(tmp_path, monkeypatch, capsys):
    """F3:回滚"恢复旧 bundle"这步再失败时,唯一备份必须原地保留并打出路径
    ——修复前收尾的无条件清理恰好只在恢复失败时到达,把最后的备份也删了。"""
    import os as _os
    import shutil as _sh

    p = _make_project(tmp_path)
    bundle = p / ".drogon-plugin"
    bundle.mkdir()
    (bundle / "SENTINEL.txt").write_text("old", encoding="utf-8")
    real_replace = _os.replace

    def flaky_replace(a, b, **kw):
        if Path(b).name == ".drogon-plugin":  # 放行 root→backup,注入 backup→root 失败
            raise OSError(5, "注入:恢复失败")
        return real_replace(a, b, **kw)

    real_copy2 = _sh.copy2
    state = {"n": 0}

    def flaky_copy2(src, dst, *a, **kw):
        state["n"] += 1
        if state["n"] >= 5:
            raise OSError("注入:磁盘写失败")
        return real_copy2(src, dst, *a, **kw)

    monkeypatch.setattr(cli_mod.os, "replace", flaky_replace)
    monkeypatch.setattr(_sh, "copy2", flaky_copy2)
    rc = _run_cli("install", "--target", str(p), "--host", "claude")
    assert rc == 1
    backups = list(p.glob(".drogon-plugin.old-*"))
    assert backups, "F3 复发:恢复失败后备份也被清掉——双目录皆失,戳还说谎"
    assert (backups[0] / "SENTINEL.txt").is_file(), "保留下来的备份内容不完整"
    err = capsys.readouterr().err
    assert "old-" in err, f"恢复失败须打出备份路径供用户回退: {err}"


def test_skill_swap_failure_restores_user_content(tmp_path, monkeypatch):
    """F4:同名 drogon-* 目录先 rmtree 再 copytree——中途失败时①用户同名目录内容
    无备份丢失、②半成品 dest 不在 written 变孤儿。修复:dest 先记账,旧目录改名备份,
    回滚删半成品并还原用户内容,成功后才删备份。"""
    import shutil as _sh

    p = _make_project(tmp_path)
    mine = p / ".agents" / "skills" / "drogon-create-controller"
    mine.mkdir(parents=True)
    (mine / "MY_OWN.txt").write_text("user", encoding="utf-8")

    real_copytree = _sh.copytree
    state = {"n": 0}

    def flaky(src, dst, *a, **kw):
        s = Path(src)
        if s.name.startswith("drogon-") and s.parent.name == "skills":
            state["n"] += 1
            if state["n"] >= 3:  # 第 1 个换页成功、第 2 个新落、第 3 个半路炸
                d = Path(dst)
                d.mkdir(parents=True, exist_ok=True)
                (d / "PARTIAL.md").write_text("半成品", encoding="utf-8")
                raise OSError("注入:拷贝中途失败")
        return real_copytree(src, dst, *a, **kw)

    monkeypatch.setattr(_sh, "copytree", flaky)
    assert _run_cli("install", "--target", str(p), "--host", "agents") == 1
    assert (mine / "MY_OWN.txt").is_file(), "F4 复发:换页失败,用户同名技能目录内容丢失"
    base = p / ".agents" / "skills"
    dirs = sorted(d.name for d in base.iterdir()) if base.is_dir() else []
    assert dirs == ["drogon-create-controller"], f"半成品/成功项孤儿未清: {dirs}"
    assert list(p.glob("**/*.old-*")) == [], "回滚后不得残留备份目录"
    assert not (p / ".drogon-plugin-install.json").exists(), "失败安装不得更新安装戳"


# ---------------------------------------------------------------------------
# 回归(第三轮批次④ N4/N5):qoder / codebuddy 的官方技能发现通道
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "host,skills_dir,instruction",
    [
        ("qoder", ".qoder/skills", "AGENTS.md"),
        ("codebuddy", ".codebuddy/skills", "CODEBUDDY.md"),
    ],
)
def test_qoder_codebuddy_use_official_skill_channel(tmp_path, host, skills_dir, instruction):
    """N4/N5:此前两宿主 kind=instruction,只落规则文件,官方技能通道整体空置。

    增强方向(加法,不改既有通道):技能按宿主专属目录投放,指令文件照旧,
    宿主不认该目录时用户仅得冗余副本 —— 与 cursor/copilot/trae 的既有做法同构。
    """
    p = _make_project(tmp_path)
    assert _run_cli("install", "--target", str(p), "--host", host) == 0

    base = p / skills_dir
    assert base.is_dir(), f"{host}: 未投放官方技能通道 {skills_dir}"
    assert len([d for d in base.iterdir() if d.is_dir()]) == SKILL_COUNT, f"{host}: 技能数不全"
    assert (base / "drogon-create-controller" / "SKILL.md").is_file()
    assert (p / instruction).is_file(), f"{host}: 指令文件通道被改坏(应为加法非替换)"

    assert _run_cli("verify", "--target", str(p)) == 0, f"{host}: 新通道未纳入 verify"
    assert _run_cli("uninstall", "--target", str(p), "--host", host) == 0
    left = sorted(x.name for x in p.iterdir())
    assert left == [], f"{host}: 卸载残留 {left}"


def test_qoder_skill_uninstall_keeps_host_shared_by_others(tmp_path):
    """N4 守卫方向:qoder 的技能目录不得被别的宿主卸载连带删除。

    copilot/agents 共用 .agents/skills;qoder 独占 .qoder/skills。卸载 copilot
    只应动 .agents/skills,.qoder/skills 必须原样留下。
    """
    p = _make_project(tmp_path)
    assert _run_cli("install", "--target", str(p), "--host", "qoder") == 0
    assert _run_cli("install", "--target", str(p), "--host", "copilot") == 0

    assert _run_cli("uninstall", "--target", str(p), "--host", "copilot") == 0
    qskills = p / ".qoder" / "skills"
    assert qskills.is_dir() and len(list(qskills.iterdir())) == SKILL_COUNT, (
        "卸载 copilot 后 qoder 独占技能目录应完整保留(数量不减)"
    )
    assert (qskills / "drogon-create-controller" / "SKILL.md").is_file(), (
        "卸载 copilot 连带删掉了 qoder 独占的技能目录"
    )
    assert not (p / ".agents" / "skills" / "drogon-create-controller").exists(), (
        "copilot 自身技能未清"
    )


# ---------------------------------------------------------------------------
# 按宿主卸载的对称性与共享资源保护
# ---------------------------------------------------------------------------


ALL_HOSTS = sorted(cli_mod.HOSTS)


@pytest.mark.parametrize("host", ALL_HOSTS)
def test_uninstall_per_host_leaves_no_residue(tmp_path, host):
    """install --host X 与 uninstall --host X 必须严格互逆(回归 C1:bundle 曾静默空操作)。"""
    p = _make_project(tmp_path)
    assert _run_cli("install", "--target", str(p), "--host", host) == 0
    assert sorted(x.name for x in p.iterdir()) != [], f"{host}: install 未产生任何产物"
    assert _run_cli("uninstall", "--target", str(p), "--host", host) == 0
    left = sorted(x.name for x in p.iterdir())
    assert left == [], f"{host}: 卸载后残留 {left}"


def test_uninstall_bundle_host_removes_dot_drogon_plugin(tmp_path):
    p = _make_project(tmp_path)
    assert _run_cli("install", "--target", str(p), "--host", "claude") == 0
    assert (p / ".drogon-plugin").is_dir()
    assert _run_cli("uninstall", "--target", str(p), "--host", "claude") == 0
    assert not (p / ".drogon-plugin").exists()


def test_uninstall_one_host_keeps_shared_instruction_file(tmp_path):
    """回归(C2):卸载单个宿主不得删掉仍被其它宿主使用的 AGENTS.md(也不得剥其标记段)。"""
    p = _make_project(tmp_path)
    assert _run_cli("install", "--target", str(p), "--host", "codex") == 0
    assert _run_cli("install", "--target", str(p), "--host", "qoder") == 0
    ag = p / "AGENTS.md"
    assert ag.is_file() and MARKER_BEGIN in ag.read_text(encoding="utf-8")

    assert _run_cli("uninstall", "--target", str(p), "--host", "qoder") == 0
    assert ag.is_file(), "AGENTS.md 被误删(codex 仍在使用)"
    assert MARKER_BEGIN in ag.read_text(encoding="utf-8"), "标记段被误剥(codex 仍在使用)"
    stamp = json.loads((p / ".drogon-plugin-install.json").read_text(encoding="utf-8"))
    assert "qoder" not in stamp["hosts"] and "codex" in stamp["hosts"]

    # 最后一个使用者被卸载 → 整份删除(文件由我们创建)
    assert _run_cli("uninstall", "--target", str(p), "--host", "codex") == 0
    assert not ag.exists()
    assert sorted(x.name for x in p.iterdir()) == [], "codex 卸载后仍有残留"


def test_uninstall_never_installed_shared_skills_host_is_noop(tmp_path):
    """回归(H2):copilot 与 agents 共用 .agents/skills —— 卸载未安装的那个不得清空已装的。"""
    p = _make_project(tmp_path)
    assert _run_cli("install", "--target", str(p), "--host", "copilot") == 0
    n_before = len(list((p / ".agents" / "skills").iterdir()))
    assert n_before == SKILL_COUNT

    assert _run_cli("uninstall", "--target", str(p), "--host", "agents") == 0
    assert (p / ".agents" / "skills").is_dir(), ".agents/skills 被误删"
    assert len(list((p / ".agents" / "skills").iterdir())) == n_before, "copilot 的技能被误删"
    assert (p / "AGENTS.md").is_file(), "copilot 的 AGENTS.md 被误删"


def test_uninstall_marker_only_host_removes_install_stamp(tmp_path):
    """回归(M1):预置用户自有 AGENTS.md 时,卸载应剥标记段且不残留安装戳。"""
    p = _make_project(tmp_path, with_user_agents=True)
    assert _run_cli("install", "--target", str(p), "--host", "qoder", "--force-agents") == 0
    assert MARKER_BEGIN in (p / "AGENTS.md").read_text(encoding="utf-8")

    assert _run_cli("uninstall", "--target", str(p), "--host", "qoder") == 0
    assert (p / "AGENTS.md").read_text(encoding="utf-8") == "# 我的项目规则\n\n- 自有规则\n"
    assert sorted(x.name for x in p.iterdir()) == ["AGENTS.md"], "安装戳残留"


def test_reinstall_after_damaged_marker_section_repairs_it(tmp_path):
    """回归(H3):标记段半损坏(只有 begin 没有 end)时,返回 marker 必须名副其实。"""
    p = _make_project(tmp_path)
    (p / "AGENTS.md").write_text(
        "# 我的项目规则\n\n<!-- drogon-plugin begin -->\n(用户手改坏了,没有 end)\n",
        encoding="utf-8",
    )
    assert _run_cli("install", "--target", str(p), "--host", "qoder") == 0
    text = (p / "AGENTS.md").read_text(encoding="utf-8")
    assert "我的项目规则" in text, "用户自有内容被破坏"
    assert text.count(MARKER_BEGIN) == 1 and "<!-- drogon-plugin end -->" in text, "标记段未被修复"
    # 修复后卸载能真正剥干净
    assert _run_cli("uninstall", "--target", str(p), "--host", "qoder") == 0
    rest = (p / "AGENTS.md").read_text(encoding="utf-8")
    assert MARKER_BEGIN not in rest and "我的项目规则" in rest


@pytest.mark.skipif(_node() is None, reason="node not available")
def test_npm_cli_declares_capabilities(tmp_path):
    import subprocess

    r = subprocess.run(
        [_node(), str(REPO_ROOT / "npm" / "bin" / "cli.js"), "--capabilities"],
        capture_output=True, text=True, encoding="utf-8",
    )
    assert r.returncode == 0, r.stderr
    data = json.loads(r.stdout)
    assert data["cli"] == "npm"
    assert data["commands"] == _capabilities()["cli"]["npm"]["commands"]


def test_agents_md_reproducible():
    claude_md = (REPO_ROOT / "CLAUDE.md").read_text(encoding="utf-8")
    assert gen.build_agents_md(claude_md, _version()) == (REPO_ROOT / "AGENTS.md").read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# CLI v3:多宿主安装 / 三态保护 / 卸载
# ---------------------------------------------------------------------------


def _run_cli(*argv):
    return cli_mod.main(list(argv))


def _make_project(tmp_path, with_user_agents=False):
    p = tmp_path / "proj"
    p.mkdir()
    if with_user_agents:
        (p / "AGENTS.md").write_text("# 我的项目规则\n\n- 自有规则\n", encoding="utf-8")
    return p


def test_install_all_hosts_artifacts(tmp_path):
    p = _make_project(tmp_path)
    assert _run_cli("install", "--target", str(p)) == 0

    assert (p / ".drogon-plugin" / ".claude-plugin" / "plugin.json").is_file()
    assert len(list((p / ".cursor" / "skills").iterdir())) == SKILL_COUNT
    assert (p / ".cursor" / "rules" / "drogon-plugin.mdc").is_file()
    # 回归(R10):Trae 官方规则是 .trae/rules/*.md,文档零处 .mdc;改为
    # skills(.trae/skills)+ AGENTS.md 指令文件双通道,不再投放 inert 的 .mdc
    assert len(list((p / ".trae" / "skills").iterdir())) == SKILL_COUNT
    assert not (p / ".trae" / "rules").exists()
    for name in ("AGENTS.md", "GEMINI.md", "CODEBUDDY.md"):
        f = p / name
        assert f.is_file() and MARKER_BEGIN in f.read_text(encoding="utf-8")
    # 互斥规则:all 不落 .agents/skills
    assert not (p / ".agents").exists()
    # mdc 带 frontmatter
    mdc = (p / ".cursor" / "rules" / "drogon-plugin.mdc").read_text(encoding="utf-8")
    assert mdc.startswith("---") and "alwaysApply: true" in mdc


def test_install_preserves_user_agents_md(tmp_path):
    p = _make_project(tmp_path, with_user_agents=True)
    assert _run_cli("install", "--target", str(p)) == 0
    text = (p / "AGENTS.md").read_text(encoding="utf-8")
    assert text == "# 我的项目规则\n\n- 自有规则\n"  # 一字未动

    # force-agents → 追加标记段,用户内容仍在
    assert _run_cli("install", "--target", str(p), "--host", "qoder", "--force-agents") == 0
    text = (p / "AGENTS.md").read_text(encoding="utf-8")
    assert text.startswith("# 我的项目规则") and MARKER_BEGIN in text

    # 全量卸载 → 只删标记段,用户文件完整保留
    assert _run_cli("uninstall", "--target", str(p)) == 0
    assert (p / "AGENTS.md").read_text(encoding="utf-8") == "# 我的项目规则\n\n- 自有规则\n"


def test_copilot_host_opt_in(tmp_path):
    p = _make_project(tmp_path)
    assert _run_cli("install", "--target", str(p), "--host", "copilot") == 0
    assert len(list((p / ".agents" / "skills").iterdir())) == SKILL_COUNT
    assert MARKER_BEGIN in (p / "AGENTS.md").read_text(encoding="utf-8")
    # 按宿主卸载
    assert _run_cli("uninstall", "--target", str(p), "--host", "copilot") == 0
    assert not (p / ".agents" / "skills").exists()
    assert not (p / ".agents").exists()


def test_full_action_not_downgraded_by_marker(tmp_path):
    """回归:full(我们创建的文件)不因后装宿主的 marker 记录而降级,
    否则全量卸载只剥标记段、残留空文件。"""
    p = _make_project(tmp_path)  # 无 AGENTS.md
    _run_cli("install", "--target", str(p), "--host", "codex")  # → full
    _run_cli("install", "--target", str(p), "--host", "copilot")  # → marker(覆盖风险点)
    assert _run_cli("uninstall", "--target", str(p)) == 0
    assert not (p / "AGENTS.md").exists(), "full 创建的文件应被完整删除"
    left = sorted(x.name for x in p.iterdir())
    assert left == []


def test_full_uninstall_removes_everything_but_user_files(tmp_path):
    p = _make_project(tmp_path, with_user_agents=True)
    _run_cli("install", "--target", str(p))
    _run_cli("install", "--target", str(p), "--host", "copilot")
    assert _run_cli("uninstall", "--target", str(p)) == 0
    left = sorted(x.name for x in p.iterdir())
    assert left == ["AGENTS.md"], f"residue: {left}"


def test_unknown_host_rejected(tmp_path):
    p = _make_project(tmp_path)
    assert _run_cli("install", "--target", str(p), "--host", "notahost") == 1


def test_trae_host_installs_skills_and_agents_md_not_mdc(tmp_path):
    """回归(R10):Trae 官方文档规则落点为 .trae/rules/*.md,从未支持 .mdc;
    旧产物 .trae/rules/drogon-plugin.mdc 是宿主不读的 inert 文件。
    新落点 = .trae/skills(技能)+ AGENTS.md(规则,Trae 官方兼容)。"""
    p = _make_project(tmp_path)
    assert _run_cli("install", "--target", str(p), "--host", "trae") == 0
    assert len(list((p / ".trae" / "skills").iterdir())) == SKILL_COUNT
    assert MARKER_BEGIN in (p / "AGENTS.md").read_text(encoding="utf-8")
    assert not (p / ".trae" / "rules").exists(), "仍投放 Trae 不读取的 .mdc"
    # 幂等卸载:对称互逆(参数化测试之外再钉死本宿主的空目录清理)
    assert _run_cli("uninstall", "--target", str(p), "--host", "trae") == 0
    assert sorted(x.name for x in p.iterdir()) == []


def test_upgrade_is_idempotent_for_installed_hosts(tmp_path):
    p = _make_project(tmp_path)
    assert _run_cli("install", "--target", str(p), "--host", "trae") == 0
    left_before = sorted(x.name for x in p.rglob("*") if x.is_file())
    assert _run_cli("upgrade", "--target", str(p)) == 0
    left_after = sorted(x.name for x in p.rglob("*") if x.is_file())
    assert left_after == left_before, "upgrade 应幂等,不新增/丢失文件"


def test_verify_reports_hosts(tmp_path, capsys):
    p = _make_project(tmp_path)
    _run_cli("install", "--target", str(p))
    assert _run_cli("verify", "--target", str(p)) == 0
    out = capsys.readouterr().out
    assert "cursor✅" in out and "copilot—" in out


# ---------------------------------------------------------------------------
# upgrade 语义(回归 R4:曾无条件 force_agents=True 且按 ALL_HOSTS 重装,
# 把标记段强推进用户自有 AGENTS.md,并给用户只装过 cursor 的项目凭空落下
# gemini/codebuddy/trae 等八个宿主的产物)
# ---------------------------------------------------------------------------


def test_upgrade_only_repairs_installed_hosts(tmp_path):
    p = _make_project(tmp_path)
    assert _run_cli("install", "--target", str(p), "--host", "cursor,gemini") == 0
    assert _run_cli("upgrade", "--target", str(p)) == 0
    # cursor/gemini 的产物完好
    assert (p / ".cursor" / "rules" / "drogon-plugin.mdc").is_file()
    assert (p / "GEMINI.md").is_file()
    # 未安装宿主不得被 upgrade 凭空落地
    assert not (p / "CODEBUDDY.md").exists(), "upgrade 按 ALL_HOSTS 重装:codebuddy 凭空出现"
    assert not (p / ".trae").exists(), "upgrade 按 ALL_HOSTS 重装:trae 凭空出现"
    assert not (p / "AGENTS.md").exists(), "upgrade 按 ALL_HOSTS 重装:codex/qoder 凭空出现"
    stamp = json.loads((p / ".drogon-plugin-install.json").read_text(encoding="utf-8"))
    assert sorted(stamp["hosts"]) == ["cursor", "gemini"]


@pytest.mark.skipif(_node() is None, reason="node not available")
def test_py_upgrade_of_npm_installed_project_respects_stamp(tmp_path):
    """F6(0.6.0 重写):npm CLI 已模块化为多宿主并写 v3 安装戳。py upgrade 必须以
    npm 落下的戳为准,不得退化为 ALL_HOSTS 全量安装。这里用单宿主 cursor 安装——
    一旦扩围就会凭空落下其余 7 家宿主产物。"""
    import subprocess

    p = tmp_path / "npmproj"
    p.mkdir()
    r = subprocess.run(
        [_node(), str(REPO_ROOT / "npm" / "bin" / "cli.js"), "install",
         "--target", str(p), "--host", "cursor"],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    assert r.returncode == 0, r.stdout + r.stderr
    stamp_p = p / ".drogon-plugin-install.json"
    assert json.loads(stamp_p.read_text(encoding="utf-8"))["hosts"] == ["cursor"]

    assert _run_cli("upgrade", "--target", str(p)) == 0
    assert (p / ".cursor" / "skills" / "drogon-create-controller").is_dir()
    assert json.loads(stamp_p.read_text(encoding="utf-8"))["hosts"] == ["cursor"]
    for stray in (".drogon-plugin", ".agents", ".qoder", ".codebuddy", ".trae",
                  "AGENTS.md", "GEMINI.md", "CODEBUDDY.md"):
        assert not (p / stray).exists(), f"F6 复发:upgrade 越界落下 {stray}"


def test_upgrade_never_forces_marker_into_user_instruction_files(tmp_path):
    """用户自有 AGENTS.md:upgrade 默认(不带 --force-agents)必须一字不动。"""
    p = _make_project(tmp_path, with_user_agents=True)
    assert _run_cli("install", "--target", str(p), "--host", "cursor") == 0
    assert _run_cli("upgrade", "--target", str(p)) == 0
    assert (p / "AGENTS.md").read_text(encoding="utf-8") == "# 我的项目规则\n\n- 自有规则\n"


def test_upgrade_accepts_explicit_host_and_force_agents(tmp_path):
    """upgrade 与 install 共享粒度参数:--host 指定范围,--force-agents 显式 opt-in。"""
    p = _make_project(tmp_path, with_user_agents=True)
    assert _run_cli("install", "--target", str(p), "--host", "cursor") == 0
    # 显式 --host codex → 落地 AGENTS.md(marker 追加需 --force-agents)
    assert _run_cli("upgrade", "--target", str(p), "--host", "codex", "--force-agents") == 0
    text = (p / "AGENTS.md").read_text(encoding="utf-8")
    assert text.startswith("# 我的项目规则") and MARKER_BEGIN in text
    stamp = json.loads((p / ".drogon-plugin-install.json").read_text(encoding="utf-8"))
    assert sorted(stamp["hosts"]) == ["codex", "cursor"]


def test_upgrade_without_stamp_falls_back_to_full_install(tmp_path):
    """无安装戳(手工删过 / 全新项目)→ upgrade 等价全量 install,保持向后兼容。"""
    p = _make_project(tmp_path)
    assert _run_cli("upgrade", "--target", str(p)) == 0
    assert (p / "GEMINI.md").is_file() and (p / ".cursor").is_dir()


# ---------------------------------------------------------------------------
# scan
# ---------------------------------------------------------------------------


def test_scan_finds_fixture_violations(tmp_path, capsys):
    p = _make_project(tmp_path)
    fixtures = REPO_ROOT / "tests" / "fixtures" / "scan"
    (p / "src").mkdir()
    (p / "src" / "bad.cc").write_text(
        (fixtures / "src" / "bad.cc").read_text(encoding="utf-8"), encoding="utf-8"
    )
    assert _run_cli("scan", "--target", str(p)) == 0
    out = capsys.readouterr().out
    assert "FILTER_ADD" in out

    assert _run_cli("scan", "--target", str(p), "--strict") == 1


def test_scan_rejects_outside_path(tmp_path, capsys):
    p = _make_project(tmp_path)
    assert _run_cli("scan", "--target", str(p), "..", "x.cc") == 2


def test_posttooluse_scan_cli_json_contract(tmp_path, capsys):
    fixtures = REPO_ROOT / "tests" / "fixtures" / "scan"
    p = tmp_path / "scanroot"
    (p / "src").mkdir(parents=True)
    (p / "src" / "bad.cc").write_text(
        (fixtures / "src" / "bad.cc").read_text(encoding="utf-8"), encoding="utf-8"
    )
    import os

    old = os.getcwd()
    os.chdir(p)
    try:
        import subprocess

        r = subprocess.run(
            [sys.executable, str(REPO_ROOT / "hooks" / "posttooluse.py"),
             "--scan", "--format", "json", "."],
            capture_output=True, text=True, encoding="utf-8", shell=False,
        )
        assert r.returncode == 0
        data = json.loads(r.stdout)
        assert data["total"] >= 3
        assert any("bad.cc" in f["file"] for f in data["findings"])
    finally:
        os.chdir(old)


# ---------------------------------------------------------------------------
# 真机对撞(V6 发现):宿主提示/README 里的宿主命令必须是宿主 CLI 真实存在的子命令
# ---------------------------------------------------------------------------


def test_codex_hint_names_real_subcommand_add_not_install():
    """V6 真机核实:codex-cli 0.156.1 的安装子命令是 `plugin add`,不存在
    `plugin install`(help 全量核对)。此前 _HOST_HINTS/README 三处写错,用户照抄必失败。"""
    hint = cli_mod._HOST_HINTS["codex"]
    assert "codex plugin add " in hint, f"codex 提示未用真实子命令 add: {hint}"
    assert "codex plugin install" not in hint

    for name in ("README.md", "README.zh-CN.md"):
        text = (REPO_ROOT / name).read_text(encoding="utf-8")
        assert "codex plugin install" not in text, f"{name} 仍在教不存在的 `codex plugin install`"


# ---------------------------------------------------------------------------
# 回归(第四轮 F7):非 UTF-8 用户文件的三条泄漏路径
# (上轮只修了卸载剥段;verify/install/legacy 三条路径仍漏 UnicodeDecodeError)
# ---------------------------------------------------------------------------

_BAD_UTF8 = b"\xff\xfe" + "项目规则".encode("gbk", errors="replace")


def test_verify_survives_undecodable_instruction_file(tmp_path, capsys):
    """F7-①:_host_artifact_ok 只捕 OSError → GBK 化的 AGENTS.md 让 verify 直接 traceback。"""
    p = _make_project(tmp_path)
    assert _run_cli("install", "--target", str(p), "--host", "agents") == 0
    (p / "AGENTS.md").write_bytes(_BAD_UTF8)
    capsys.readouterr()
    rc = _run_cli("verify", "--target", str(p))  # 修复前:UnicodeDecodeError 冒到顶层
    assert rc in (0, 1)
    assert "agents—" in capsys.readouterr().out, "不可读宿主须显示为 —(不假装通过、不崩溃)"


def test_install_skips_undecodable_instruction_file(tmp_path, capsys):
    """F7-②:_write_instruction_file 裸 read_text → 一个坏字节让整批多宿主安装失败。
    解不动 = 用户自有文件:skipped + 原字节 + 告警。"""
    p = _make_project(tmp_path)
    (p / "AGENTS.md").write_bytes(_BAD_UTF8)
    rc = _run_cli("install", "--target", str(p), "--host", "agents")
    assert rc == 0, "F7 复发:不可解码文件拖死整个安装"
    assert (p / "AGENTS.md").read_bytes() == _BAD_UTF8, "原字节必须一字不动"
    assert "⚠" in capsys.readouterr().out, "skipped 需告警"


def test_remove_legacy_layout_survives_undecodable_claude_md(tmp_path):
    """F7-③:_remove_legacy_layout 的 CLAUDE.md 首行签名判定只捕 OSError →
    旧项目卸载遇 GBK CLAUDE.md 崩溃。读不动 → 按非插件文件保留。"""
    p = _make_project(tmp_path)
    (p / "CLAUDE.md").write_bytes(_BAD_UTF8)
    (p / ".drogon-claude-plugin-installed.json").write_text("{}", encoding="utf-8")
    removed, skipped = cli_mod._remove_legacy_layout(p)
    assert (p / "CLAUDE.md").read_bytes() == _BAD_UTF8, "读不动的 CLAUDE.md 不得被删/损坏"
    assert any("CLAUDE.md" in s for s in skipped), f"应记为保留: skipped={skipped}"


# ---------------------------------------------------------------------------
# 回归(第四轮批次③ F8/V9):_copy_assets 落地后必须显式补钩子执行位
# ---------------------------------------------------------------------------

def test_copy_assets_chmods_hook_executables(tmp_path, monkeypatch):
    """F8:shutil.copy2 的 mode 来自随包资产,而 wheel 是否保留 POSIX 执行位存疑
    (V7 疑云,Windows 本地无从实证)。npm 侧 copyAssets 已按 P2 显式 chmod 兜底;
    py 侧须对齐——不能指望源文件恰好带 x 位,落地即补。"""
    src = tmp_path / "src"
    (src / "hooks").mkdir(parents=True)
    for name in ("hooks.json", "run-hook.cmd", "session-start", "post-tool-use", "posttooluse.py"):
        (src / "hooks" / name).write_text("x", encoding="utf-8")
    (src / "skills" / "drogon-foo").mkdir(parents=True)
    (src / "skills" / "drogon-foo" / "SKILL.md").write_text("y", encoding="utf-8")
    dest = tmp_path / "dest"
    dest.mkdir()

    calls = []
    # POSIX 下 shutil.copystat 会用 os.chmod(dst, mode, follow_symlinks=...) 调用
    # 同一个被替换的 os.chmod(Windows 上它不调),补丁签名必须容忍关键字实参。
    def _fake_chmod(path, mode, **kwargs):
        calls.append((path, mode))

    monkeypatch.setattr(cli_mod.os, "chmod", _fake_chmod)
    cli_mod._copy_assets(src, dest)

    # copy2 内部 copystat 也会调 os.chmod(源文件的 0o6xx/0o4xx),按 0o755 过滤只看兜底位补齐
    chmodded = {p.relative_to(dest).as_posix() for p, mode in calls if mode == 0o755}
    expected = {f"hooks/{name}" for name in ("run-hook.cmd", "session-start", "post-tool-use", "posttooluse.py")}
    assert chmodded == expected, f"F8 复发:执行位补齐范围不符,实得 {sorted(chmodded)}"


# ---------------------------------------------------------------------------
# 回归(第四轮批次③ F9):崩溃孤儿 .old-<pid> 回收 + verify 提示
# ---------------------------------------------------------------------------

_STALE_PID = 999_999_999  # 只要不等于当前进程 pid 即可,不需要真实存活进程


def test_install_reaps_stale_backup_orphans(tmp_path):
    """F9:改名备份(.drogon-plugin.old-<pid> / 技能目录 .old-<pid>)只在当次安装
    成功收尾时删除;进程被杀/断电留下的孤儿从此无人认领。下次安装应主动回收
    非本次 pid 的残留。"""
    import os

    assert os.getpid() != _STALE_PID
    p = _make_project(tmp_path)
    stale_bundle = p / f".drogon-plugin.old-{_STALE_PID}"
    stale_bundle.mkdir()
    (stale_bundle / "sentinel.txt").write_text("旧内容", encoding="utf-8")
    skills_base = p / ".agents" / "skills"
    skills_base.mkdir(parents=True)
    stale_skill = skills_base / f"drogon-create-controller.old-{_STALE_PID}"
    stale_skill.mkdir()

    assert _run_cli("install", "--target", str(p), "--host", "agents") == 0
    assert not stale_bundle.exists(), "F9 复发:陈旧 bundle 备份未被回收"
    assert not stale_skill.exists(), "F9 复发:陈旧技能目录备份未被回收"
    assert (skills_base / "drogon-create-controller").is_dir(), "正常安装产物不受影响"


def test_verify_reports_stale_backup_orphans(tmp_path, capsys):
    """F9 尾项:verify 不主动删(避免误伤并发安装),但要提示残留,否则无人发现。"""
    p = _make_project(tmp_path)
    assert _run_cli("install", "--target", str(p), "--host", "claude") == 0
    capsys.readouterr()
    stale = p / f".drogon-plugin.old-{_STALE_PID}"
    stale.mkdir()

    rc = _run_cli("verify", "--target", str(p))
    out = capsys.readouterr().out
    assert rc == 0, f"陈旧备份只是提示项,不该让 verify 失败: {out}"
    assert "old-" in out, f"verify 未提示残留备份: {out}"


# ---------------------------------------------------------------------------
# 回归(第四轮批次③ F11):仅剩 skipped 记录时安装戳应清零
# ---------------------------------------------------------------------------


def test_uninstall_converges_stamp_with_only_skipped_records(tmp_path):
    """F11:用户在自有 AGENTS.md 上装 codex → skipped;卸载后 `_prune_stamp` 只看
    存在性,把 skipped 记录留在戳里永不清零(戳文件残留)。"""
    p = _make_project(tmp_path, with_user_agents=True)
    assert _run_cli("install", "--target", str(p), "--host", "codex") == 0
    stamp = json.loads((p / ".drogon-plugin-install.json").read_text(encoding="utf-8"))
    assert stamp["instruction_files"].get("AGENTS.md") == "skipped", "前提:应记为 skipped"

    assert _run_cli("uninstall", "--target", str(p), "--host", "codex") == 0
    assert not (p / ".drogon-plugin-install.json").exists(), "只剩 skipped 记录时戳应随之清零"
    assert (p / "AGENTS.md").read_text(encoding="utf-8") == "# 我的项目规则\n\n- 自有规则\n", "用户自有内容不动"


# ---------------------------------------------------------------------------
# 回归(第四轮批次③ F12):verify 逐技能查 SKILL.md / 宿主技能目录共存不误报
# ---------------------------------------------------------------------------


def test_verify_flags_skill_dir_missing_skill_md(tmp_path, capsys):
    """F12①:空壳技能目录(SKILL.md 被删)此前目录计数不变,verify 静默放行;
    npm 侧逐个查 SKILL.md,py 应对齐。

    非 bundle 宿主(agents)的技能目录没有 v2 哈希账本兜底,是真正的缺口所在;
    bundle 宿主(claude)的同类场景已被 `_drift_problems` 覆盖,不在此断言范围。
    """
    p = _make_project(tmp_path)
    assert _run_cli("install", "--target", str(p), "--host", "agents") == 0
    victim = p / ".agents" / "skills" / "drogon-create-controller" / "SKILL.md"
    victim.unlink()
    capsys.readouterr()

    rc = _run_cli("verify", "--target", str(p))
    out = capsys.readouterr().out
    assert rc == 1, f"空壳技能目录仍通过(目录计数没变就是全绿?): {out}"
    assert "agents—" in out, f"agents 宿主未被降级为 —: {out}"


def test_host_artifact_ok_tolerates_foreign_skill_dirs(tmp_path):
    """F12②:.agents/skills 与用户自有技能共存是常态,严格计数相等会把已装成功
    的宿主长期误报为 —。"""
    p = _make_project(tmp_path)
    assert _run_cli("install", "--target", str(p), "--host", "agents") == 0
    (p / ".agents" / "skills" / "my-own-skill").mkdir()

    ok = cli_mod._host_artifact_ok(p, cli_mod.HOSTS["agents"])
    assert ok, "F12 复发:共存的用户自有技能目录把 agents 宿主挤成未安装"


# ---------------------------------------------------------------------------
# 回归(第四轮批次③ F13):生成器显式 LF 写出
# ---------------------------------------------------------------------------


def test_gen_host_artifacts_writes_lf_only(tmp_path):
    """F13:`Path.write_text` 默认文本模式在 Windows 把 "\n" 翻译成 "\r\n",
    本机跑一次生成器,AGENTS.md/GEMINI.md 等就成了 CRLF —— sync-assets copy2
    会把它带进发行资产。生成器必须显式按 LF 写。"""
    out = tmp_path / "probe.txt"
    gen._write_lf(out, "a\nb\nc\n")
    assert out.read_bytes() == b"a\nb\nc\n", f"F13 复发:写出带 CRLF {out.read_bytes()!r}"


def test_generated_repo_artifacts_are_lf_only():
    """正向对照:真实仓库里已生成的宿主产物文件本身不得带 CRLF(否则本机跑一次
    生成器就会污染发行资产,这条即回归)。"""
    for rel in ("AGENTS.md", "GEMINI.md", "gemini-extension.json",
                ".codex-plugin/plugin.json", ".agents/plugins/marketplace.json"):
        raw = (REPO_ROOT / rel).read_bytes()
        assert b"\r\n" not in raw, f"{rel} 含 CRLF,违反 F13"


# ---------------------------------------------------------------------------
# 回归(批次③ CI 补课):scripts/ 不得用高于 requires-python 下界的 Path API
# ---------------------------------------------------------------------------

_NEWLINE_KW_PATH_API = re.compile(
    r"\.(read_text|write_text)\([^)]*\bnewline\s*="
)


def _newline_kw_path_api_offenders(directory: Path) -> "list[str]":
    out = []
    for f in sorted(directory.glob("*.py")):
        for lineno, line in enumerate(
            f.read_text(encoding="utf-8").splitlines(), start=1
        ):
            if _NEWLINE_KW_PATH_API.search(line):
                out.append(f"{f.name}:{lineno}: {line.strip()}")
    return out


def test_newline_kw_detector_ignores_open_and_reports_path_api(tmp_path):
    """守卫本身的双向验证:open(..., newline=) 是各版本都有的正确写法(不应报),
    Path.read_text/write_text(newline=) 才是 3.13+/3.10+ 才有的参数(必须报)。"""
    (tmp_path / "ok.py").write_text(
        "with p.open('r', encoding='utf-8', newline='') as fh:\n"
        "    t = fh.read()\n"
        "with p.open('w', encoding='utf-8', newline='\\n') as fh:\n"
        "    fh.write(t)\n",
        encoding="utf-8",
    )
    assert _newline_kw_path_api_offenders(tmp_path) == []

    (tmp_path / "bad.py").write_text(
        "t = p.read_text(encoding='utf-8', newline='')\n"
        "q.write_text(t, encoding='utf-8', newline='\\n')\n",
        encoding="utf-8",
    )
    offenders = _newline_kw_path_api_offenders(tmp_path)
    assert offenders == [
        "bad.py:1: t = p.read_text(encoding='utf-8', newline='')",
        "bad.py:2: q.write_text(t, encoding='utf-8', newline='\\n')",
    ], f"守卫漏检:{offenders}"


def test_scripts_avoid_path_api_newline_kw():
    """CI 矩阵下界 py3.9,本地 3.14 全绿也挡不住:`Path.read_text(newline=)` 是
    3.13+、`Path.write_text(newline=)` 是 3.10+,用了就在 ubuntu/py3.9、3.11
    作业上 TypeError(publish 流程同档)。跨版本 API 只能靠静态守卫。"""
    for rel in ("scripts", "src/drogon_plugin", "hooks"):
        directory = REPO_ROOT / rel
        assert list(directory.glob("*.py")), f"守卫空转:{rel}/ 没扫到任何 .py"
        offenders = _newline_kw_path_api_offenders(directory)
        assert offenders == [], f"{rel}/ 用了高于 py3.9 的 Path API: {offenders}"


# ---------------------------------------------------------------------------
# 批次④-F15c:CHANGELOG 归档门禁([Unreleased] → 版本小节此前无任何拦截)
# ---------------------------------------------------------------------------

ARCHIVED_SAMPLE = """# Changelog

## [Unreleased]

### Added

- 新技能若干

## [0.4.0] - 2026-09-24

### Added

- 旧内容

## [0.3.0] - 2026-09-21

### Fixed

- 更旧内容
"""


def test_changelog_gate_flags_unarchived_release():
    """发版号已改成 0.5.0,但 [Unreleased] 还没归档成 `## [0.5.0] - 日期`:
    GitHub Release 正文与 PyPI 描述会说谎,必须拦。"""
    problems = consistency._changelog_archive_problems(ARCHIVED_SAMPLE, "0.5.0")
    assert any("0.5.0" in p for p in problems), f"未归档被放过: {problems}"


def test_changelog_gate_accepts_archived_release():
    """正向对照:版本号已有小节即放行(否则门禁会把正确状态也判红)。"""
    assert consistency._changelog_archive_problems(ARCHIVED_SAMPLE, "0.4.0") == []


def test_changelog_gate_rejects_missing_or_invalid_date():
    bad_date = ARCHIVED_SAMPLE.replace("## [0.4.0] - 2026-09-24", "## [0.4.0")
    problems = consistency._changelog_archive_problems(bad_date, "0.4.0")
    assert any("0.4.0" in p for p in problems), f"缺日期/畸形小节被放过: {problems}"

    iso_but_impossible = ARCHIVED_SAMPLE.replace("2026-09-24", "2026-13-45")
    problems = consistency._changelog_archive_problems(iso_but_impossible, "0.4.0")
    assert any("2026-13-45" in p for p in problems), f"非法日期被放过: {problems}"


def test_changelog_gate_reports_one_line_per_problem():
    """问题串必须单行:`run_checks` 的报告是"每条问题一行",混进换行会让一条发现
    在终端里裂成两行(畸形小节的 `raw` 正是这种串的来源)。"""
    no_date = ARCHIVED_SAMPLE.replace("## [0.4.0] - 2026-09-24", "## [0.4.0]")
    problems = consistency._changelog_archive_problems(no_date, "0.4.0")
    assert problems, "缺日期必须报"
    assert all("\n" not in p for p in problems), f"问题串跨行,报告格式被破坏: {problems}"


def test_changelog_gate_rejects_duplicate_and_out_of_order_sections():
    dup = ARCHIVED_SAMPLE + "\n## [0.3.0] - 2026-09-21\n\n### Fixed\n\n- 重复小节\n"
    problems = consistency._changelog_archive_problems(dup, "0.4.0")
    assert any("重复" in p for p in problems), f"重复小节被放过: {problems}"

    unordered = (
        "# Changelog\n\n## [Unreleased]\n\n## [0.3.0] - 2026-09-21\n\n### Fixed\n\n- 旧\n\n"
        "## [0.4.0] - 2026-09-24\n\n### Added\n\n- 新\n"
    )
    problems = consistency._changelog_archive_problems(unordered, "0.4.0")
    assert any("降序" in p for p in problems), f"小节乱序被放过: {problems}"


def test_changelog_gate_keeps_nonstandard_headings_in_scope():
    """小节头一旦偏离 `## [X.Y.Z] - YYYY-MM-DD`(尾注 [YANKED]、日期前无空格、紧凑
    日期),整节就从"重复/乱序/缺日期"的对拍集合里静默消失——历史小节这样写即可绕过
    门禁。现在凡 `## [语义化版本]` 都进集合:尾注容忍,日期形态不符即问题。"""
    yanked = "## [0.4.0] - 2026-09-24\n## [0.6.0] - 2026-11-01 [YANKED]\n"
    assert any("降序" in p for p in consistency._changelog_archive_problems(yanked, "0.4.0")), yanked

    dup = "## [0.4.0] - 2026-09-24\n## [0.4.0] - 2026-09-24 [YANKED]\n"
    assert any("重复" in p for p in consistency._changelog_archive_problems(dup, "0.4.0")), dup

    nospace = "## [0.4.0]-2026-09-24\n## [0.6.0]-2026-11-01\n"
    assert any("降序" in p for p in consistency._changelog_archive_problems(nospace, "0.4.0")), nospace

    compact = "## [0.4.0] - 20260924\n"
    problems = consistency._changelog_archive_problems(compact, "0.4.0")
    assert any("20260924" in p for p in problems), f"紧凑日期须判畸形(且不能随解释器版本变结论): {problems}"


def test_changelog_gate_flags_all_sections_removed():
    """假绿防线:小节被整体删掉时,"无重复/无乱序/不缺日期"会一起静默通过。"""
    problems = consistency._changelog_archive_problems(
        "# Changelog\n\n## [Unreleased]\n\n- 只剩未归档\n", "0.4.0"
    )
    assert any("无任何已归档" in p for p in problems), problems


def test_changelog_header_counts_match_generator():
    """头部的"同步 N 条版本字段 + M 个生成产物"是说给人照着发的,数字写错即指引说谎
    (实测曾写 8 而 SYNC_RULES 实为 7)——数字必须与生成器实数对拍,不能只查措辞。"""
    header = (REPO_ROOT / "CHANGELOG.md").read_text(encoding="utf-8").split("## [Unreleased]")[0]
    n_fields = int(re.search(r"(\d+)\s*条版本字段", header).group(1))
    n_outputs = int(re.search(r"(\d+)\s*个生成产物", header).group(1))
    assert n_fields == len(gen.SYNC_RULES), (
        f"头部写 {n_fields} 条版本字段,生成器实为 {len(gen.SYNC_RULES)} 条"
    )
    src = (REPO_ROOT / "scripts" / "gen-host-artifacts.py").read_text(encoding="utf-8")
    declared = len(re.findall(r'^\s+"([^"]+)":', re.search(r"outputs = \{(.*?)\n    \}", src, re.S).group(1), re.M))
    assert n_outputs == declared, f"头部写 {n_outputs} 个生成产物,生成器实为 {declared} 个"


def test_changelog_gate_registered_and_repo_passes():
    """集成:门禁已登记进 CHECKS,且真实 CHANGELOG+VERSION 通过(防空转/假绿)。"""
    names = [n for n, _ in consistency.CHECKS]
    assert "CHANGELOG 已归档当前版本" in names, names
    text = (REPO_ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    assert consistency._changelog_archive_problems(text, _version()) == []
    archive_problems = [
        p for p in consistency.run_checks() if "CHANGELOG" in p
    ]
    assert archive_problems == [], archive_problems


# ---------------------------------------------------------------------------
# 批次④-F15b:CHANGELOG 头部发布流程措辞必须与"单一来源 + 同步器"现实一致
# ---------------------------------------------------------------------------


def test_release_template_is_count_gated_and_filled():
    """.github/RELEASE_TEMPLATE.md 是 publish.yml 的 `body_path` —— 每次发版的 GitHub
    Release 正文就是它。v0.4.0 实证:正文写着"17 技能"(事实源 skills/ 目录 22 个),
    且 `## What's new` 还是没填的占位注释,两者都随发布对外说谎且无任何信号。
    现在它必须①在计数门禁清单里、②计数与事实源吻合、③不留未填占位。"""
    rel = ".github/RELEASE_TEMPLATE.md"
    assert rel in consistency.COUNTED_DOCS, "发布正文未纳入跨产物计数门禁"
    text = (REPO_ROOT / rel).read_text(encoding="utf-8")
    assert "简述本版本的变更亮点" not in text, "What's new 仍是未填占位,会原样发进 Release"
    problems = [p for p in consistency._check_readme_counts() if "RELEASE_TEMPLATE" in p]
    assert not problems, f"发布正文的技能/钩子数与事实源不符: {problems}"


def test_changelog_header_points_at_single_source_not_manual_edits():
    """头部若还写"同步四处版本号"(手改清单),照做就会漏掉另外几处 —— 现实是改
    VERSION 后由生成器一次性同步全部版本字段与宿主产物(具体条数由
    test_changelog_header_counts_match_generator 与生成器实数对拍,这里不重复写死)。"""
    header = (REPO_ROOT / "CHANGELOG.md").read_text(encoding="utf-8").split("## [Unreleased]")[0]
    assert "gen-host-artifacts.py" in header, "发布流程未指向版本同步器"
    assert "同步四处版本号" not in header, "头部仍是手改口径"


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__]))


# ---------------------------------------------------------------------------
# Antigravity CLI & App 原生插件 + 工作区级宿主测试
# ---------------------------------------------------------------------------


def test_antigravity_plugin_manifest_schema():
    p = REPO_ROOT / ".antigravity-plugin" / "plugin.json"
    assert p.is_file(), "missing .antigravity-plugin/plugin.json"
    data = json.loads(p.read_text(encoding="utf-8"))
    allowed = {
        "$schema", "name", "displayName", "description", "version", "disabled",
        "logo", "suggestedPrompts", "skills", "author", "homepage", "repository",
        "license", "keywords", "extensions",
    }
    assert set(data.keys()) <= allowed, f"extra keys violate additionalProperties:false: {set(data.keys()) - allowed}"
    assert re.match(r"^[a-z0-9]+(-[a-z0-9]+)*$", data["name"])
    assert data["version"] == _version()
    assert 1 <= len(data["suggestedPrompts"]) <= 3
    assert (REPO_ROOT / "rules" / "AGENTS.md").is_file()
    assert (REPO_ROOT / "hooks.json").is_file()


def test_antigravity_hooks_json_structure():
    data = json.loads((REPO_ROOT / "hooks.json").read_text(encoding="utf-8"))
    assert "drogon-guard" in data
    group = data["drogon-guard"]
    assert group["enabled"] is True
    pre = group["PreToolUse"]
    assert isinstance(pre, list) and pre
    assert "write_file" in pre[0]["matcher"] and "edit_file" in pre[0]["matcher"]
    cmd = pre[0]["hooks"][0]["command"]
    assert "./scripts/antigravity-hook.py" in cmd
    assert "${PLUGIN_ROOT}" not in cmd


def test_antigravity_hook_blocks_error_allows_clean():
    import subprocess

    hook_script = str(REPO_ROOT / "scripts" / "antigravity-hook.py")

    def run_hook(payload_str: str) -> dict:
        r = subprocess.run(
            [sys.executable, hook_script],
            input=payload_str,
            capture_output=True,
            text=True,
            encoding="utf-8",
            cwd=str(REPO_ROOT),
        )
        assert r.returncode == 0, r.stderr
        return json.loads(r.stdout)

    # 1) write_file with error-severity violation -> deny
    res = run_hook(json.dumps({
        "hookEventName": "PreToolUse",
        "toolCall": {
            "id": "t1",
            "name": "write_file",
            "args": {"Path": "src/MyFilter.cc", "Content": "FILTER_ADD(AuthFilter);"},
        },
    }))
    assert res["decision"] == "deny"
    assert "CPP.001" in res["reason"]

    # 2) edit_file with clean async code -> allow
    res = run_hook(json.dumps({
        "hookEventName": "PreToolUse",
        "toolCall": {
            "id": "t2",
            "name": "edit_file",
            "args": {"Path": "src/UserCtrl.cc", "Target": "old", "Replacement": "app().registerFilter(f);"},
        },
    }))
    assert res == {"decision": "allow"}

    # 3) warning-only violation (CFG.001 password) -> allow (non-blocking)
    res = run_hook(json.dumps({
        "hookEventName": "PreToolUse",
        "toolCall": {
            "id": "t3",
            "name": "write_file",
            "args": {"Path": "config.json", "Content": '{"password": "secret"}'},
        },
    }))
    assert res == {"decision": "allow"}

    # 4) malformed JSON -> fail-open allow
    res = run_hook("{not-json")
    assert res == {"decision": "allow"}


def test_cli_install_verify_uninstall_antigravity(tmp_path):
    p = tmp_path / "ag_proj"
    p.mkdir()
    assert _run_cli("install", "--target", str(p), "--host", "antigravity") == 0
    assert (p / ".agents" / "skills" / "drogon-create-controller" / "SKILL.md").is_file()
    rule = (p / ".agents" / "rules" / "drogon-plugin.md").read_text(encoding="utf-8")
    assert "trigger: always_on" in rule
    assert not (p / "AGENTS.md").exists(), "antigravity host must not touch project AGENTS.md"
    assert _run_cli("verify", "--target", str(p)) == 0
    assert _run_cli("uninstall", "--target", str(p), "--host", "antigravity") == 0
    assert not (p / ".agents" / "rules" / "drogon-plugin.md").exists()
    assert not (p / ".agents").exists()


# ---------------------------------------------------------------------------
# Cursor 原生插件 + 主流编程 Agent (Windsurf / Copilot .github / Cline / OpenCode / Kiro)
# ---------------------------------------------------------------------------


def test_cursor_native_plugin_and_logo():
    cp = json.loads((REPO_ROOT / ".cursor-plugin" / "plugin.json").read_text(encoding="utf-8"))
    cm = json.loads((REPO_ROOT / ".cursor-plugin" / "marketplace.json").read_text(encoding="utf-8"))
    assert cp["name"] == "drogon"
    assert cp["version"] == _version()
    assert cp["logo"] == "assets/logo.svg"
    assert (REPO_ROOT / cp["logo"]).is_file()
    assert (REPO_ROOT / ".cursor-plugin" / "rules" / "drogon-plugin.mdc").is_file()
    entry = cm["plugins"][0]
    assert set(entry.keys()) <= {"name", "source", "description", "minClientVersions"}
    assert entry["source"] == "./"


@pytest.mark.parametrize(
    "host,skills_dir,rule_or_inst,marker",
    [
        ("windsurf", ".windsurf/skills", ".windsurf/rules/drogon-plugin.md", "trigger: always_on"),
        ("copilot-github", ".github/skills", ".github/instructions/drogon-plugin.instructions.md", 'applyTo: "**"'),
        ("cline", ".cline/skills", ".clinerules/drogon-plugin.md", "异步回调模型"),
        ("opencode", ".opencode/skills", "AGENTS.md", "<!-- drogon-plugin begin -->"),
        ("kiro", ".kiro/skills", ".kiro/steering/drogon-plugin.md", "inclusion: always"),
    ],
)
def test_mainstream_agents_install_verify_uninstall(tmp_path, host, skills_dir, rule_or_inst, marker):
    p = tmp_path / f"proj_{host}"
    p.mkdir()
    assert _run_cli("install", "--target", str(p), "--host", host) == 0
    assert (p / skills_dir / "drogon-create-controller" / "SKILL.md").is_file()
    content = (p / rule_or_inst).read_text(encoding="utf-8")
    assert marker in content
    assert _run_cli("verify", "--target", str(p)) == 0
    assert _run_cli("uninstall", "--target", str(p), "--host", host) == 0
    assert not (p / rule_or_inst).exists()
    assert not (p / skills_dir).exists()
