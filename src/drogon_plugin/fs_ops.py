"""文件系统操作、资产校验、陈旧备份回收、三态指令文件与安装戳读写。"""

import hashlib
import json
import os
import re
import shutil
import sys
from pathlib import Path

from .hosts import HOSTS, _OUR_DIR_CANDIDATES

_ASSETS_PREFIX = "drogon_plugin_assets"
_INSTALL_DIR = ".drogon-plugin"
_LEGACY_STAMP = ".drogon-claude-plugin-installed.json"
_MANIFEST = ".drogon-plugin-manifest.json"
_LEGACY_MANIFEST = ".drogon-claude-plugin-v2.json"
_STAMP_V3 = ".drogon-plugin-install.json"

_CLAUDE_MD_MARKER = "# Drogon 后端开发规则"
_MARKER_BEGIN = "<!-- drogon-plugin begin -->"
_MARKER_END = "<!-- drogon-plugin end -->"

_EXPECTED_HOOK_FILES = (
    "hooks.json",
    "run-hook.cmd",
    "session-start",
    "post-tool-use",
    "posttooluse.py",
)
_HOOK_EXEC_FILES = tuple(f for f in _EXPECTED_HOOK_FILES if f != "hooks.json")
_EXPECTED_HOOK_EVENTS = 2

_PKG_VERSION: "str | None" = None

_MARKER_SECTION_RE = re.compile(
    re.escape(_MARKER_BEGIN) + r"[\s\S]*?" + re.escape(_MARKER_END) + r"\n?"
)
_MARKER_LINE_RE = re.compile(
    r"^[ \t]*(?:" + re.escape(_MARKER_BEGIN) + r"|" + re.escape(_MARKER_END) + r")[ \t]*$\n?",
    re.M,
)


def _version() -> str:
    global _PKG_VERSION
    if _PKG_VERSION is None:
        try:
            from importlib.metadata import version

            _PKG_VERSION = version("drogon-skills")
        except Exception:
            _PKG_VERSION = "dev"
    return _PKG_VERSION


def _find_assets() -> Path:
    here = Path(__file__).resolve().parent
    return here / _ASSETS_PREFIX


def _skill_count_of(skills_dir: Path) -> int:
    if not skills_dir.is_dir():
        return 0
    return len([d for d in skills_dir.iterdir() if d.is_dir()])


def _bundled_skill_count() -> int:
    """随包技能数(实枚举)。资产缺失时返回 0 —— M4′ 后 0 即"包残缺",判失败不降级。"""
    return _skill_count_of(_find_assets() / "skills")


def _active_bundled_skill_count() -> int:
    """支持测试通过 monkeypatch.setattr(cli_mod, '_bundled_skill_count', ...) 覆盖。"""
    cli_mod = sys.modules.get("drogon_plugin.cli")
    fn = getattr(cli_mod, "_bundled_skill_count", None) if cli_mod else None
    return fn() if callable(fn) else _bundled_skill_count()


def _bundled_skill_names() -> "list[str]":
    """随包技能名(实枚举),与 `_bundled_skill_count` 同源。"""
    skills_root = _find_assets() / "skills"
    if not skills_root.is_dir():
        return []
    return sorted(d.name for d in skills_root.iterdir() if d.is_dir())


def _skills_ok(skills_dir: Path) -> bool:
    """每个随包技能都必须落盘且带 SKILL.md。"""
    if not _active_bundled_skill_count():
        return False
    for name in _bundled_skill_names():
        d = skills_dir / name
        if not d.is_dir() or not (d / "SKILL.md").is_file():
            return False
    return True


def _project_dir(args) -> Path:
    raw = getattr(args, "target", None) or str(Path.cwd())
    p = Path(raw).expanduser().resolve()
    if not p.is_dir():
        raise ValueError(f"目标目录不存在或不是目录: {p}")
    if p.parent == p:
        raise ValueError(f"拒绝在文件系统根目录操作: {p}")
    if p == Path.home():
        raise ValueError(f"拒绝在用户主目录操作: {p}")
    return p


def _list_assets(root: Path):
    return (p for p in root.rglob("*") if p.is_file())


def _is_ignored_rel(rel: str) -> bool:
    return "__pycache__" in Path(rel).parts


def _file_hashes(root: Path, skip: "set[str] | None" = None) -> dict:
    skip = skip or set()
    out = {}
    for f in sorted(_list_assets(root)):
        rel = f.relative_to(root).as_posix()
        if rel in skip or _is_ignored_rel(rel):
            continue
        out[rel] = hashlib.sha256(f.read_bytes()).hexdigest()
    return out


def _copy_assets(src_root: Path, target_root: Path) -> int:
    count = 0
    for f in _list_assets(src_root):
        rel = f.relative_to(src_root)
        dest = target_root / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(f, dest)
        count += 1
    for name in _HOOK_EXEC_FILES:
        f = target_root / "hooks" / name
        if f.is_file():
            os.chmod(f, 0o755)
    return count


def _stale_backup_candidates(project: Path) -> "list[Path]":
    my_pid = str(os.getpid())
    out = []
    for d in project.glob(f"{_INSTALL_DIR}.old-*"):
        if d.is_dir() and d.name.rsplit(".old-", 1)[-1] != my_pid:
            out.append(d)
    for skills_dir in {c.get("skills_dir") for c in HOSTS.values() if c.get("skills_dir")}:
        base = project / skills_dir
        if not base.is_dir():
            continue
        for d in base.glob("drogon-*.old-*"):
            if d.is_dir() and d.name.rsplit(".old-", 1)[-1] != my_pid:
                out.append(d)
    return out


def _reap_stale_backups(project: Path) -> int:
    n = 0
    for d in _stale_backup_candidates(project):
        shutil.rmtree(d, ignore_errors=True)
        n += 1
    return n


def _load_manifest(plugin_root: Path) -> dict:
    p = plugin_root / ".claude-plugin" / "plugin.json"
    if not p.is_file():
        raise FileNotFoundError(f"缺少插件清单: {p}")
    return json.loads(p.read_text(encoding="utf-8"))


def _plugin_version(plugin_root: Path) -> "str | None":
    try:
        return str(_load_manifest(plugin_root).get("version", "?"))
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return None


def _legacy_signature_ok(project: Path) -> bool:
    if not (project / _LEGACY_STAMP).is_file():
        return False
    return (
        (project / "skills" / "drogon-create-controller").is_dir()
        and (project / "hooks" / "posttooluse.py").is_file()
    )


def _detect_bundle_layout(project: Path):
    if (project / _INSTALL_DIR / ".claude-plugin" / "plugin.json").is_file():
        return "v2", project / _INSTALL_DIR
    if _legacy_signature_ok(project):
        return "legacy", project
    return None, None


def _remove_legacy_layout(project: Path):
    removed, skipped = [], []
    if not (project / _LEGACY_STAMP).is_file():
        return removed, skipped
    for name, sig in (
        ("skills", "drogon-create-controller/SKILL.md"),
        ("hooks", "posttooluse.py"),
        (".claude-plugin", "plugin.json"),
        (".zcode-plugin", "plugin.json"),
    ):
        p = project / name
        if not p.exists():
            continue
        if (p / sig).exists():
            shutil.rmtree(p)
            removed.append(name)
        else:
            skipped.append(name)
    md = project / "CLAUDE.md"
    if md.is_file():
        first_line = ""
        try:
            first_line = md.read_text(encoding="utf-8").split("\n", 1)[0].strip()
        except (OSError, UnicodeDecodeError):
            pass
        if first_line == _CLAUDE_MD_MARKER:
            md.unlink()
            removed.append("CLAUDE.md")
        else:
            skipped.append("CLAUDE.md(项目自有,已保留)")
    (project / _LEGACY_STAMP).unlink()
    removed.append(_LEGACY_STAMP)
    return removed, skipped


def _write_instruction_file(project: Path, name: str, content: str, force: bool):
    p = project / name
    section = f"{_MARKER_BEGIN}\n{content.rstrip()}\n{_MARKER_END}\n"
    if not p.exists():
        p.write_text(section, encoding="utf-8")
        return "full"
    try:
        text = p.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return "skipped"
    if _MARKER_SECTION_RE.search(text):
        p.write_text(_MARKER_SECTION_RE.sub(section.rstrip("\n") + "\n", text), encoding="utf-8")
        return "marker"
    if _MARKER_BEGIN in text or _MARKER_END in text:
        cleaned = _MARKER_LINE_RE.sub("", text).rstrip()
        body = f"{cleaned}\n\n{section}" if cleaned else section
        p.write_text(body, encoding="utf-8")
        return "marker"
    if force:
        p.write_text(text.rstrip() + "\n\n" + section, encoding="utf-8")
        return "marker"
    return "skipped"


def _strip_marker_section(project: Path, name: str) -> bool:
    p = project / name
    if not p.is_file():
        return False
    try:
        text = p.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return False
    if not _MARKER_SECTION_RE.search(text):
        return False
    new = _MARKER_LINE_RE.sub("", _MARKER_SECTION_RE.sub("", text))
    new = re.sub(r"\n{3,}", "\n\n", new)
    p.write_text(new.rstrip() + "\n", encoding="utf-8")
    return True


def _read_json(p: Path) -> dict:
    if not p.is_file():
        return {}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}
    return data if isinstance(data, dict) else {}


def _load_stamp(project: Path) -> dict:
    return _read_json(project / _STAMP_V3)


def _save_stamp(project: Path, data: dict) -> None:
    (project / _STAMP_V3).write_text(
        json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def _cleanup_empty_dirs(project: Path) -> None:
    for rel in _OUR_DIR_CANDIDATES:
        d = project / rel
        try:
            if d.is_dir() and not any(d.iterdir()):
                d.rmdir()
        except OSError:
            pass


def _instruction_has_foreign_content(project: Path, name: str) -> bool:
    p = project / name
    if not p.is_file():
        return False
    try:
        text = p.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return True
    residual = _MARKER_LINE_RE.sub("", _MARKER_SECTION_RE.sub("", text)).strip()
    return bool(residual)


def _drop_full_instruction(project: Path, name: str, removed: list) -> None:
    if _instruction_has_foreign_content(project, name):
        stripped = _strip_marker_section(project, name)
        removed.append(
            f"{name}(已剥标记段,保留用户内容)" if stripped
            else f"{name}(保留:含自有内容,无可剥标记段或文件不可读)"
        )
        print(
            f"   ⚠ {name} 含插件标记段之外的自有内容(疑似用户追加)或不可读。\n"
            f"       已保留文件未整删;请自行核对该文件剩余内容。"
        )
    else:
        (project / name).unlink()
        removed.append(name)


def _prune_stamp(project: Path, stamp: dict) -> None:
    stamp["files"] = [f for f in stamp.get("files", []) if (project / f).exists()]
    stamp["instruction_files"] = {
        n: a
        for n, a in stamp.get("instruction_files", {}).items()
        if a != "skipped" and (project / n).exists()
    }
