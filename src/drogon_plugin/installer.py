"""安装、校验、升级与卸载核心流程(含失败回滚与共享资源引用计数)。"""

import json
import os
import shutil
import sys
from pathlib import Path

from .fs_ops import (
    _EXPECTED_HOOK_EVENTS,
    _EXPECTED_HOOK_FILES,
    _INSTALL_DIR,
    _LEGACY_MANIFEST,
    _MANIFEST,
    _MARKER_BEGIN,
    _STAMP_V3,
    _active_bundled_skill_count,
    _cleanup_empty_dirs,
    _copy_assets,
    _detect_bundle_layout,
    _drop_full_instruction,
    _file_hashes,
    _find_assets,
    _load_manifest,
    _load_stamp,
    _plugin_version,
    _project_dir,
    _prune_stamp,
    _read_json,
    _reap_stale_backups,
    _remove_legacy_layout,
    _save_stamp,
    _skill_count_of,
    _skills_ok,
    _stale_backup_candidates,
    _strip_marker_section,
    _version,
    _write_instruction_file,
)
from .hosts import HOSTS, _parse_hosts, _print_hints, render_rule_content


def _rollback_install(
    project: Path,
    written: list,
    instruction_files: dict,
    renames: "list",
    err: Exception,
) -> None:
    for rel in written:
        p = project / rel
        try:
            if p.is_dir():
                shutil.rmtree(p, ignore_errors=True)
            elif p.exists():
                p.unlink(missing_ok=True)
        except OSError:
            pass
    for backup, final in renames:
        try:
            if not backup.exists():
                continue
            if final.exists():
                if final.is_dir():
                    shutil.rmtree(final, ignore_errors=True)
                else:
                    final.unlink(missing_ok=True)
            os.replace(backup, final)
        except OSError:
            print(
                f"⚠ 回滚时无法恢复 {final}(旧目录被占用?)。\n"
                f"   旧内容完整保留在备份:{backup}\n"
                f"   请关闭占用该目录的程序后手动移回,或重新运行 install。",
                file=sys.stderr,
            )
    for name, action in instruction_files.items():
        path = project / name
        try:
            if action == "full":
                path.unlink(missing_ok=True)
            elif action == "marker":
                _strip_marker_section(project, name)
        except OSError:
            pass
    _cleanup_empty_dirs(project)
    print(f"❌ 安装中途失败,已回滚本次写入:{err}", file=sys.stderr)


def cmd_install(args) -> int:
    from . import PLUGIN_VERSION

    try:
        project = _project_dir(args)
        hosts = _parse_hosts(getattr(args, "host", None))
        src_root = _find_assets()
        if not src_root.is_dir():
            raise FileNotFoundError(f"未找到插件资产目录({src_root}),请确认包安装完整。")
    except (ValueError, FileNotFoundError) as e:
        print(f"❌ {e}", file=sys.stderr)
        return 1

    reaped = _reap_stale_backups(project)
    if reaped:
        print(f"   ♻️  已回收 {reaped} 处陈旧安装备份(*.old-<pid>)")

    force = bool(getattr(args, "force_agents", False))
    written: list = []
    instruction_files: dict = {}
    agents_md = (
        (src_root / "AGENTS.md").read_text(encoding="utf-8")
        if (src_root / "AGENTS.md").is_file()
        else ""
    )

    installed_hosts = []
    renames: "list" = []
    rollback_extra: "list" = []
    try:
        for host in hosts:
            conf = HOSTS[host]
            kind = conf["kind"]

            if kind == "bundle":
                root = project / _INSTALL_DIR
                if root.exists():
                    backup = root.with_name(f"{root.name}.old-{os.getpid()}")
                    if backup.exists():
                        shutil.rmtree(backup, ignore_errors=True)
                    os.replace(root, backup)
                    renames.append((backup, root))
                rollback_extra.append(str(root.relative_to(project)))
                count = _copy_assets(src_root, root)
                (root / _MANIFEST).write_text(
                    json.dumps(
                        {
                            "source": "pypi:drogon-skills",
                            "cli_version": _version(),
                            "plugin_version": _plugin_version(root) or PLUGIN_VERSION,
                            "files": count,
                            "hashes": _file_hashes(root, skip={_MANIFEST}),
                        },
                        indent=2,
                    ),
                    encoding="utf-8",
                )
                installed_hosts.extend(["claude", "zcode"])
                continue

            if kind.startswith("skills"):
                skills_src = src_root / "skills"
                dest_base = project / conf["skills_dir"]
                n = 0
                for d in sorted(skills_src.iterdir()):
                    if not d.is_dir():
                        continue
                    dest = dest_base / d.name
                    rel = str(dest.relative_to(project))
                    if rel not in written:
                        written.append(rel)
                    if dest.exists():
                        bak = dest.with_name(f"{d.name}.old-{os.getpid()}")
                        if bak.exists():
                            shutil.rmtree(bak, ignore_errors=True)
                        os.replace(dest, bak)
                        renames.append((bak, dest))
                    shutil.copytree(d, dest)
                    n += 1
                print(f"   [{host}] 技能 {n} 个 → {conf['skills_dir']}")

            if "rulefile" in kind:
                rf = project / conf["rule_file"]
                rf.parent.mkdir(parents=True, exist_ok=True)
                fmt = conf.get("rule_format", "cursor_mdc")
                rf.write_text(render_rule_content(fmt, agents_md), encoding="utf-8")
                written.append(str(rf.relative_to(project)))
                print(f"   [{host}] 规则 → {conf['rule_file']}")

            if "instruction" in kind:
                name = conf["file"]
                if not agents_md:
                    print(f"   [{host}] ⚠ 资产缺 AGENTS.md,跳过 {name}")
                    continue
                action = _write_instruction_file(project, name, agents_md, force=force)
                _rank = {"full": 3, "marker": 2, "skipped": 1}
                if _rank.get(action, 0) >= _rank.get(instruction_files.get(name, ""), 0):
                    instruction_files[name] = action
                if action == "skipped":
                    print(
                        f"   [{host}] ⚠ {name} 已存在,未改动(项目自有文件不受触碰)。\n"
                        f"       合并方式:加 <!-- drogon-plugin begin/end --> 标记段,"
                        f"或 --force-agents 追加(卸载只删标记段)"
                    )
                else:
                    print(f"   [{host}] 规则 → {name}({action})")

            installed_hosts.append(host)
    except KeyboardInterrupt:
        _rollback_install(
            project, written + rollback_extra, instruction_files, renames,
            Exception("用户中断(Ctrl+C)"),
        )
        return 130
    except Exception as e:
        _rollback_install(project, written + rollback_extra, instruction_files, renames, e)
        return 1

    for backup, _final in renames:
        shutil.rmtree(backup, ignore_errors=True)

    stamp = _load_stamp(project)
    rank = {"full": 3, "marker": 2, "skipped": 1}
    merged_instructions = dict(stamp.get("instruction_files", {}))
    for name, action in instruction_files.items():
        if rank.get(action, 0) >= rank.get(merged_instructions.get(name, ""), 0):
            merged_instructions[name] = action
    stamp.update(
        {
            "version": PLUGIN_VERSION,
            "hosts": sorted(set(stamp.get("hosts", []) + installed_hosts)),
            "files": sorted(set(stamp.get("files", []) + written)),
            "instruction_files": merged_instructions,
        }
    )
    _save_stamp(project, stamp)

    print(f"✅ 安装完成:宿主 {', '.join(sorted(set(installed_hosts)))}")
    _print_hints(sorted(set(installed_hosts)))
    return 0


def _host_artifact_ok(project: Path, conf: dict) -> bool:
    kind = conf["kind"]
    if kind == "bundle":
        return (project / _INSTALL_DIR / ".claude-plugin" / "plugin.json").is_file()
    ok = True
    if kind.startswith("skills"):
        ok = ok and _skills_ok(project / conf["skills_dir"])
    if "rulefile" in kind:
        ok = ok and (project / conf["rule_file"]).is_file()
    if "instruction" in kind:
        p = project / conf["file"]
        if not p.is_file():
            ok = False
        else:
            try:
                ok = ok and (_MARKER_BEGIN in p.read_text(encoding="utf-8"))
            except (OSError, UnicodeDecodeError):
                ok = False
    return ok


def _drift_problems(plugin_root: Path) -> list:
    recorded = _read_json(plugin_root / _MANIFEST).get("hashes")
    if not isinstance(recorded, dict) or not recorded:
        # 0.6.x 及更早 bundle 的清单为旧名,兼容读取;upgrade 重装 bundle 后即换成新名
        recorded = _read_json(plugin_root / _LEGACY_MANIFEST).get("hashes")
    if not isinstance(recorded, dict) or not recorded:
        return []
    current = _file_hashes(plugin_root, skip={_MANIFEST})
    problems = []
    missing = sorted(set(recorded) - set(current))
    modified = sorted(k for k in set(recorded) & set(current) if recorded[k] != current[k])
    added = sorted(set(current) - set(recorded))
    if missing:
        problems.append(f"资产缺失 {len(missing)} 个(如 {missing[0]});可 upgrade 重装")
    if modified:
        problems.append(f"资产被改动 {len(modified)} 个(如 {modified[0]});可 upgrade 覆盖")
    if added:
        problems.append(f"资产目录存在未受管文件 {len(added)} 个(如 {added[0]})")
    return problems


def cmd_verify(args) -> int:
    try:
        project = _project_dir(args)
    except ValueError as e:
        print(f"❌ {e}", file=sys.stderr)
        return 1

    problems: list = []
    layout, plugin_root = _detect_bundle_layout(project)
    stamp = _load_stamp(project)

    manifest_ver = "-"
    if layout == "v2":
        try:
            manifest_ver = str(_load_manifest(plugin_root).get("version", "?"))
        except (FileNotFoundError, json.JSONDecodeError) as e:
            print(f"❌ {e}", file=sys.stderr)
            return 1
        skills_dir = plugin_root / "skills"
        if not skills_dir.is_dir():
            problems.append("缺少 skills/ 目录")
        else:
            bundled = _active_bundled_skill_count()
            if _skill_count_of(skills_dir) != bundled:
                problems.append(
                    f"技能数 {_skill_count_of(skills_dir)} != 随包 {bundled}"
                    + ("(包残缺:随包技能枚举为 0,请重装/upgrade 本包)" if not bundled else "")
                )
            for name in sorted(d.name for d in skills_dir.iterdir() if d.is_dir()):
                if not (skills_dir / name / "SKILL.md").is_file():
                    problems.append(f"技能 {name} 缺少 SKILL.md")
        for f in _EXPECTED_HOOK_FILES:
            if not (plugin_root / "hooks" / f).is_file():
                problems.append(f"缺少 hooks/{f}")
        hooks_json = plugin_root / "hooks" / "hooks.json"
        if hooks_json.is_file():
            n_events = len(_read_json(hooks_json).get("hooks", {}))
            if n_events != _EXPECTED_HOOK_EVENTS:
                problems.append(f"hooks 事件数 {n_events} != 预期 {_EXPECTED_HOOK_EVENTS}")
        if not (plugin_root / "CLAUDE.md").is_file():
            problems.append("缺少 CLAUDE.md")
        if not (plugin_root / ".zcode-plugin" / "plugin.json").is_file():
            problems.append("缺少 .zcode-plugin/plugin.json")
        problems.extend(_drift_problems(plugin_root))

    host_status = {h: _host_artifact_ok(project, c) for h, c in HOSTS.items()}
    for h in stamp.get("hosts", []) if stamp else []:
        if h in host_status and not host_status[h]:
            problems.append(f"宿主 {h} 已记录安装但产物不完整/不可用,可 upgrade")

    ordered_host_status = list(host_status.items())
    print(f"📦 drogon-skills 校验 — {project}")
    print(f"   bundle   : {layout or '未安装'}(版本 {manifest_ver})")
    for idx in range(0, len(ordered_host_status), 5):
        row = "  ".join(f"{h}{'✅' if ok else '—'}" for h, ok in ordered_host_status[idx:idx + 5])
        prefix = "   宿主     : " if idx == 0 else "             "
        print(f"{prefix}{row}")
    if stamp:
        print(f"   安装记录 : v{stamp.get('version', '?')} · 宿主 {', '.join(stamp.get('hosts', []))}")

    stale = _stale_backup_candidates(project)
    if stale:
        names = ", ".join(d.name for d in sorted(stale, key=lambda d: str(d))[:3])
        more = f" 等 {len(stale)} 处" if len(stale) > 3 else ""
        print(f"   ⚠ 残留安装备份: {names}{more}(下次 install 会自动清理,也可手动删除)")

    if layout is None and not any(host_status.values()):
        print("   ❌ 未发现任何插件产物(先运行 install)")
        return 1
    if problems:
        print("   ❌ 发现问题:")
        for p in problems:
            print(f"      - {p}")
        return 1
    print("   ✅ 通过(未安装的宿主显示 —,属正常;需要时 install --host <name>)")
    return 0


def cmd_upgrade(args) -> int:
    if not getattr(args, "host", None):
        try:
            project = _project_dir(args)
            stamped = [h for h in _load_stamp(project).get("hosts", []) if h in HOSTS]
            if not stamped:
                layout, _root = _detect_bundle_layout(project)
                if layout:
                    stamped = ["claude", "zcode"]
        except ValueError:
            stamped = []
        args.host = ",".join(sorted(set(stamped))) if stamped else None
    return cmd_install(args)


def _uninstall_bundle(project: Path, conf: dict, stamp: dict, removed: list, removing: list) -> None:
    root = project / _INSTALL_DIR
    if root.is_dir():
        shutil.rmtree(root)
        removed.append(_INSTALL_DIR)


def _hosts_using_skills_dir(installed: "list[str]", skills_dir: str) -> set:
    return {
        h for h in installed
        if h in HOSTS and HOSTS[h].get("skills_dir") == skills_dir
    }


def _uninstall_skills(project: Path, conf: dict, stamp: dict, removed: list, removing: list) -> None:
    base_rel = conf["skills_dir"]
    installed = [h for h in stamp.get("hosts", []) if h in HOSTS]
    if _hosts_using_skills_dir(installed, base_rel) - set(removing):
        return
    base = project / base_rel
    if not base.is_dir():
        return
    for d in sorted(base.glob("drogon-*")):
        if not d.is_dir():
            continue
        shutil.rmtree(d)
        removed.append(str(d.relative_to(project)))


def _uninstall_rulefile(project: Path, conf: dict, stamp: dict, removed: list, removing: list) -> None:
    rf = project / conf["rule_file"]
    if rf.is_file():
        rf.unlink()
        removed.append(str(rf.relative_to(project)))


def _hosts_using_instruction(installed: "list[str]", name: str) -> set:
    return {
        h for h in installed
        if h in HOSTS and "instruction" in HOSTS[h]["kind"] and HOSTS[h]["file"] == name
    }


def _uninstall_instruction(project: Path, conf: dict, stamp: dict, removed: list, removing: list) -> None:
    name = conf["file"]
    installed = [h for h in stamp.get("hosts", []) if h in HOSTS]
    still_using = _hosts_using_instruction(installed, name) - set(removing)
    if still_using:
        return
    action = stamp.get("instruction_files", {}).get(name)
    if action == "full" and (project / name).is_file():
        _drop_full_instruction(project, name, removed)
        stamp.setdefault("instruction_files", {}).pop(name, None)
    elif _strip_marker_section(project, name):
        stamp.setdefault("instruction_files", {}).pop(name, None)
        removed.append(f"{name}(标记段)")


_UNINSTALL_COMPONENT_ACTIONS = {
    "bundle": _uninstall_bundle,
    "skills": _uninstall_skills,
    "rulefile": _uninstall_rulefile,
    "instruction": _uninstall_instruction,
}


def uninstall_component_kinds() -> "list[str]":
    return sorted(_UNINSTALL_COMPONENT_ACTIONS)


def _uninstall_actions_for(kind: str):
    try:
        return tuple(_UNINSTALL_COMPONENT_ACTIONS[part] for part in kind.split("+"))
    except KeyError as e:
        raise KeyError(f"未登记卸载动作的宿主类型组件: {e.args[0]}") from None


def _expand_bundle_group(hosts: list) -> list:
    expanded = list(hosts)
    if any(HOSTS[h]["kind"] == "bundle" for h in expanded):
        for h, conf in HOSTS.items():
            if conf["kind"] == "bundle" and h not in expanded:
                expanded.append(h)
    return expanded


def _uninstall_hosts(project: Path, hosts: list, stamp: dict) -> list:
    effective = _expand_bundle_group(hosts)
    removed: list = []
    for host in effective:
        conf = HOSTS[host]
        for action in _uninstall_actions_for(conf["kind"]):
            action(project, conf, stamp, removed, effective)
    stamp["hosts"] = [h for h in stamp.get("hosts", []) if h not in effective]
    return removed


def cmd_uninstall(args) -> int:
    try:
        project = _project_dir(args)
        spec = getattr(args, "host", None)
    except ValueError as e:
        print(f"❌ {e}", file=sys.stderr)
        return 1

    stamp = _load_stamp(project)

    if spec and spec != "all":
        try:
            hosts = _parse_hosts(spec)
        except ValueError as e:
            print(f"❌ {e}", file=sys.stderr)
            return 1
        removed = _uninstall_hosts(project, hosts, stamp)
        _cleanup_empty_dirs(project)
        _prune_stamp(project, stamp)
        if stamp.get("hosts") or stamp.get("files") or stamp.get("instruction_files"):
            _save_stamp(project, stamp)
        else:
            (project / _STAMP_V3).unlink(missing_ok=True)
        if removed:
            print(f"🗑  已按宿主移除 {len(removed)} 项")
        else:
            print("ℹ️   所选宿主无产物")
        return 0

    removed: list = []
    for name, action in stamp.get("instruction_files", {}).items():
        if action == "full" and (project / name).is_file():
            _drop_full_instruction(project, name, removed)
        elif _strip_marker_section(project, name):
            removed.append(f"{name}(标记段)")
    for rel in stamp.get("files", []):
        p = project / rel
        if p.is_dir():
            shutil.rmtree(p)
            removed.append(rel)
        elif p.is_file():
            p.unlink()
            removed.append(rel)

    root = project / _INSTALL_DIR
    if root.is_dir():
        shutil.rmtree(root)
        removed.append(_INSTALL_DIR)
    legacy_removed, skipped = _remove_legacy_layout(project)
    removed += legacy_removed

    if not stamp:
        for pattern in (
            ".cursor/skills/drogon-*",
            ".agents/skills/drogon-*",
            ".trae/skills/drogon-*",
            ".qoder/skills/drogon-*",
            ".codebuddy/skills/drogon-*",
            ".cursor/rules/drogon-plugin.mdc",
            ".agents/rules/drogon-plugin.md",
            ".windsurf/skills/drogon-*",
            ".windsurf/rules/drogon-plugin.md",
            ".github/skills/drogon-*",
            ".github/instructions/drogon-plugin.instructions.md",
            ".cline/skills/drogon-*",
            ".clinerules/drogon-plugin.md",
            ".opencode/skills/drogon-*",
            ".kiro/skills/drogon-*",
            ".kiro/steering/drogon-plugin.md",
            ".trae/rules/drogon-plugin.mdc",
        ):
            for p in project.glob(pattern):
                if p.is_dir():
                    shutil.rmtree(p)
                else:
                    p.unlink()
                removed.append(str(p.relative_to(project)))
        for name in ("AGENTS.md", "GEMINI.md", "CODEBUDDY.md"):
            if _strip_marker_section(project, name):
                removed.append(f"{name}(标记段)")

    _cleanup_empty_dirs(project)
    (project / _STAMP_V3).unlink(missing_ok=True)

    if removed:
        print(f"🗑  已从 {project} 移除 {len(removed)} 项")
        for s in skipped:
            print(f"   ⚠️  跳过 {s}")
        print("   注意:如曾用 claude plugin install 注册,另需 claude plugin uninstall drogon")
    else:
        print(f"ℹ️   未在 {project} 发现插件资产")
    return 0
