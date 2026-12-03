"""独立 API 违规扫描子命令(无钩子宿主 / CI 兜底)。"""

import importlib.util
import json
import os
import sys
from pathlib import Path

from .fs_ops import _find_assets, _project_dir


def _scan_error(args, message: str, code: int) -> int:
    if getattr(args, "format", "human") == "json":
        print(
            json.dumps(
                {"error": message, "findings": [], "total": 0},
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        print(f"❌ {message}", file=sys.stderr)
    return code


def cmd_scan(args) -> int:
    try:
        project = _project_dir(args)
    except ValueError as e:
        return _scan_error(args, str(e), 1)

    scanner_path = _find_assets() / "hooks" / "posttooluse.py"
    if not scanner_path.is_file():
        return _scan_error(args, "未找到随包扫描器(hooks/posttooluse.py)", 1)

    raw_paths = getattr(args, "paths", None) or ["."]
    safe_paths = []
    for rp in raw_paths:
        candidate = Path(rp)
        resolved = candidate.resolve() if candidate.is_absolute() else (project / candidate).resolve()
        if resolved != project and not resolved.is_relative_to(project):
            return _scan_error(args, f"拒绝扫描项目外的路径: {rp}", 2)
        safe_paths.append(str(resolved.relative_to(project)))

    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location("drogon_posttooluse_scan", scanner_path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    prev_cwd = os.getcwd()
    try:
        os.chdir(project)
        return mod.scan_paths(
            safe_paths,
            fmt=getattr(args, "format", "human"),
            strict=bool(getattr(args, "strict", False)),
        )
    finally:
        os.chdir(prev_cwd)
