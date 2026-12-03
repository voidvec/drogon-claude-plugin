/**
 * 独立 API 违规扫描子命令（对齐 src/drogon_plugin/scanner.py）。
 * 对路径执行严格工作区边界校验后，委托随包 hooks/posttooluse.py --scan 执行扫描。
 */
import { spawnSync } from 'node:child_process'
import fs from 'node:fs'
import path from 'node:path'
import { findAssets, resolveProjectDir } from './fs-ops.mjs'

function scanError(fmt, message, code) {
  if (fmt === 'json') {
    console.log(JSON.stringify({ error: message, findings: [], total: 0 }, null, 2))
  } else {
    console.error(`❌ ${message}`)
  }
  return code
}

function findPython3() {
  const candidates = [process.env.DROGON_PLUGIN_PYTHON, 'python3', 'python', 'py'].filter(Boolean)
  for (const cand of candidates) {
    const r = spawnSync(cand, ['-c', 'import sys; raise SystemExit(0 if sys.version_info >= (3, 7) else 1)'], {
      stdio: 'ignore',
    })
    if (r.status === 0) return cand
  }
  return null
}

export function cmdScan(args) {
  const fmt = args.format || 'human'
  let project
  try {
    project = resolveProjectDir(args)
  } catch (e) {
    return scanError(fmt, e.message, 1)
  }

  let scannerPath
  try {
    scannerPath = path.join(findAssets(), 'hooks', 'posttooluse.py')
  } catch (e) {
    return scanError(fmt, e.message, 1)
  }
  if (!fs.existsSync(scannerPath)) {
    return scanError(fmt, '未找到随包扫描器(hooks/posttooluse.py)', 1)
  }

  const rawPaths = args.paths && args.paths.length ? args.paths : ['.']
  const safePaths = []
  const projectReal = fs.realpathSync(project)
  for (const rp of rawPaths) {
    const candidate = path.isAbsolute(rp) ? path.resolve(rp) : path.resolve(project, rp)
    let resolved = candidate
    try {
      resolved = fs.realpathSync(candidate)
    } catch {
      /* non-existent path checked by relative containment */
    }
    const rel = path.relative(projectReal, resolved)
    if (rel.startsWith('..') || path.isAbsolute(rel)) {
      return scanError(fmt, `拒绝扫描项目外的路径: ${rp}`, 2)
    }
    safePaths.push(rel || '.')
  }

  const py = findPython3()
  if (!py) {
    return scanError(fmt, '未找到 Python 3（scan 子命令需要 Python >= 3.7）', 1)
  }

  const pyArgs = ['-B', scannerPath, '--scan', '--format', fmt]
  if (args.strict) pyArgs.push('--strict')
  pyArgs.push(...safePaths)

  const res = spawnSync(py, pyArgs, { cwd: project, stdio: 'inherit' })
  return res.status ?? 1
}
