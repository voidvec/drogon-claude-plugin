/**
 * 文件系统操作、资产校验、陈旧备份回收、三态指令文件与安装戳读写（对齐 src/drogon_plugin/fs_ops.py）。
 */
import crypto from 'node:crypto'
import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { HOSTS, OUR_DIR_CANDIDATES } from './hosts.mjs'

const __dirname = path.dirname(fileURLToPath(import.meta.url))

export const INSTALL_DIR = '.drogon-plugin'
export const LEGACY_STAMP = '.drogon-claude-plugin-installed.json'
export const MANIFEST = '.drogon-plugin-manifest.json'
export const LEGACY_MANIFEST = '.drogon-claude-plugin-v2.json'
export const STAMP_V3 = '.drogon-plugin-install.json'

export const CLAUDE_MD_MARKER = '# Drogon 后端开发规则'
export const MARKER_BEGIN = '<!-- drogon-plugin begin -->'
export const MARKER_END = '<!-- drogon-plugin end -->'

export const EXPECTED_HOOK_FILES = ['hooks.json', 'run-hook.cmd', 'session-start', 'post-tool-use', 'posttooluse.py']
export const HOOK_EXEC_FILES = [
  'hooks/run-hook.cmd',
  'hooks/session-start',
  'hooks/post-tool-use',
  'hooks/posttooluse.py',
]
export const EXPECTED_HOOK_EVENTS = 2

// 与 scripts/sync-assets.mjs 的 ASSETS+FILES 严格等价(check-consistency.py 校验)
export const MANAGED_ENTRIES = new Set([
  'skills',
  'hooks',
  '.claude-plugin',
  '.zcode-plugin',
  '.codex-plugin',
  'CLAUDE.md',
  'AGENTS.md',
  'GEMINI.md',
  'gemini-extension.json',
])

const ESC_BEGIN = MARKER_BEGIN.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
const ESC_END = MARKER_END.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
const MARKER_SECTION_RE = new RegExp(`${ESC_BEGIN}[\\s\\S]*?${ESC_END}\\n?`, 'g')
const MARKER_LINE_RE = new RegExp(`^[ \\t]*(?:${ESC_BEGIN}|${ESC_END})[ \\t]*$\\n?`, 'gm')

let ASSETS_FALLBACK = false

export function findAssets() {
  const packaged = path.join(__dirname, '..', 'assets')
  if (fs.existsSync(path.join(packaged, '.claude-plugin'))) {
    ASSETS_FALLBACK = false
    return packaged
  }
  const repoRoot = path.resolve(__dirname, '..', '..')
  if (fs.existsSync(path.join(repoRoot, '.claude-plugin', 'plugin.json'))) {
    ASSETS_FALLBACK = true
    return repoRoot
  }
  throw new Error('未找到插件资产目录。请确认包安装完整（assets/），或从源码仓库运行。')
}

export function resolveProjectDir(args) {
  const p = path.resolve(args.target || process.cwd())
  const st = fs.existsSync(p) ? fs.statSync(p) : null
  if (!st || !st.isDirectory()) throw new Error(`目标目录不存在或不是目录: ${p}`)
  if (p === path.parse(p).root) throw new Error(`拒绝在文件系统根目录操作: ${p}`)
  if (p === os.homedir()) throw new Error(`拒绝在用户主目录操作: ${p}`)
  return p
}

export function listFiles(dir, base = dir) {
  const out = []
  const isTop = dir === base
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    if (ASSETS_FALLBACK && isTop && !MANAGED_ENTRIES.has(entry.name)) continue
    if (entry.name === '__pycache__') continue
    const full = path.join(dir, entry.name)
    const rel = path.relative(base, full)
    if (entry.isDirectory()) out.push(...listFiles(full, base))
    else out.push(rel)
  }
  return out
}

export function skillCount(dir) {
  try {
    return fs.readdirSync(dir, { withFileTypes: true }).filter((d) => d.isDirectory()).length
  } catch {
    return 0
  }
}

export function bundledSkillNames() {
  try {
    const dir = path.join(findAssets(), 'skills')
    return fs
      .readdirSync(dir, { withFileTypes: true })
      .filter((d) => d.isDirectory())
      .map((d) => d.name)
      .sort()
  } catch {
    return []
  }
}

export function bundledSkillCount() {
  try {
    return skillCount(path.join(findAssets(), 'skills'))
  } catch {
    return 0
  }
}

export function skillsOk(dir) {
  const expected = bundledSkillCount()
  if (!expected) return false
  for (const name of bundledSkillNames()) {
    const sm = path.join(dir, name, 'SKILL.md')
    if (!fs.existsSync(sm) || !fs.statSync(sm).isFile()) return false
  }
  return true
}

export const asPosix = (p) => p.split(path.sep).join('/')

export function fileHashes(root, skip = new Set()) {
  const out = {}
  for (const rel of listFiles(root, root).sort()) {
    const posix = asPosix(rel)
    if (skip.has(posix) || posix.split('/').includes('__pycache__')) continue
    out[posix] = crypto.createHash('sha256').update(fs.readFileSync(path.join(root, rel))).digest('hex')
  }
  return out
}

export function copyAssets(srcRoot, targetRoot) {
  const files = listFiles(srcRoot, srcRoot)
  for (const rel of files) {
    const dest = path.join(targetRoot, rel)
    fs.mkdirSync(path.dirname(dest), { recursive: true })
    fs.copyFileSync(path.join(srcRoot, rel), dest)
  }
  for (const rel of HOOK_EXEC_FILES) {
    const full = path.join(targetRoot, rel)
    if (fs.existsSync(full) && fs.statSync(full).isFile()) {
      fs.chmodSync(full, 0o755)
    }
  }
  return files.length
}

export function staleBackupCandidates(project) {
  const myPid = String(process.pid)
  const out = []
  try {
    for (const entry of fs.readdirSync(project, { withFileTypes: true })) {
      if (entry.isDirectory() && entry.name.startsWith(`${INSTALL_DIR}.old-`)) {
        const pid = entry.name.slice(`${INSTALL_DIR}.old-`.length)
        if (pid !== myPid) out.push(path.join(project, entry.name))
      }
    }
  } catch {
    /* ignore */
  }
  const skillDirs = new Set(Object.values(HOSTS).map((c) => c.skills_dir).filter(Boolean))
  for (const rel of skillDirs) {
    const base = path.join(project, rel)
    if (!fs.existsSync(base)) continue
    try {
      for (const entry of fs.readdirSync(base, { withFileTypes: true })) {
        if (entry.isDirectory() && entry.name.startsWith('drogon-') && entry.name.includes('.old-')) {
          const pid = entry.name.split('.old-').pop()
          if (pid !== myPid) out.push(path.join(base, entry.name))
        }
      }
    } catch {
      /* ignore */
    }
  }
  return out
}

export function reapStaleBackups(project) {
  let n = 0
  for (const d of staleBackupCandidates(project)) {
    fs.rmSync(d, { recursive: true, force: true })
    n++
  }
  return n
}

export function readJson(p) {
  try {
    if (!fs.existsSync(p) || !fs.statSync(p).isFile()) return {}
    const d = JSON.parse(fs.readFileSync(p, 'utf-8'))
    return d && typeof d === 'object' && !Array.isArray(d) ? d : {}
  } catch {
    return {}
  }
}

export function loadManifest(pluginRoot) {
  const p = path.join(pluginRoot, '.claude-plugin', 'plugin.json')
  if (!fs.existsSync(p)) throw new Error(`缺少插件清单: ${p}`)
  return JSON.parse(fs.readFileSync(p, 'utf-8'))
}

export function pluginVersion(pluginRoot) {
  try {
    return String(loadManifest(pluginRoot).version || '?')
  } catch {
    return null
  }
}

export function legacySignatureOk(project) {
  return (
    fs.existsSync(path.join(project, LEGACY_STAMP)) &&
    fs.existsSync(path.join(project, 'skills', 'drogon-create-controller')) &&
    fs.existsSync(path.join(project, 'hooks', 'posttooluse.py'))
  )
}

export function detectBundleLayout(project) {
  if (fs.existsSync(path.join(project, INSTALL_DIR, '.claude-plugin', 'plugin.json'))) {
    return ['v2', path.join(project, INSTALL_DIR)]
  }
  if (legacySignatureOk(project)) return ['legacy', project]
  return [null, null]
}

export function removeLegacyLayout(project) {
  const removed = []
  const skipped = []
  const stampPath = path.join(project, LEGACY_STAMP)
  if (!fs.existsSync(stampPath)) return [removed, skipped]
  for (const [name, sig] of [
    ['skills', 'drogon-create-controller/SKILL.md'],
    ['hooks', 'posttooluse.py'],
    ['.claude-plugin', 'plugin.json'],
    ['.zcode-plugin', 'plugin.json'],
  ]) {
    const p = path.join(project, name)
    if (!fs.existsSync(p)) continue
    if (fs.existsSync(path.join(p, sig))) {
      fs.rmSync(p, { recursive: true, force: true })
      removed.push(name)
    } else {
      skipped.push(name)
    }
  }
  const md = path.join(project, 'CLAUDE.md')
  if (fs.existsSync(md) && fs.statSync(md).isFile()) {
    let firstLine = ''
    try {
      firstLine = fs.readFileSync(md, 'utf-8').split('\n')[0].trim()
    } catch {
      /* ignore */
    }
    if (firstLine === CLAUDE_MD_MARKER) {
      fs.unlinkSync(md)
      removed.push('CLAUDE.md')
    } else {
      skipped.push('CLAUDE.md(项目自有,已保留)')
    }
  }
  fs.unlinkSync(stampPath)
  removed.push(LEGACY_STAMP)
  return [removed, skipped]
}

export function writeInstructionFile(project, name, content, force) {
  const p = path.join(project, name)
  const section = `${MARKER_BEGIN}\n${content.trimEnd()}\n${MARKER_END}\n`
  if (!fs.existsSync(p)) {
    fs.writeFileSync(p, section, 'utf-8')
    return 'full'
  }
  let text
  try {
    text = fs.readFileSync(p, 'utf-8')
  } catch {
    return 'skipped'
  }
  if (new RegExp(MARKER_SECTION_RE.source).test(text)) {
    fs.writeFileSync(p, text.replace(MARKER_SECTION_RE, section), 'utf-8')
    return 'marker'
  }
  if (text.includes(MARKER_BEGIN) || text.includes(MARKER_END)) {
    const cleaned = text.replace(MARKER_LINE_RE, '').trimEnd()
    const body = cleaned ? `${cleaned}\n\n${section}` : section
    fs.writeFileSync(p, body, 'utf-8')
    return 'marker'
  }
  if (force) {
    fs.writeFileSync(p, `${text.trimEnd()}\n\n${section}`, 'utf-8')
    return 'marker'
  }
  return 'skipped'
}

export function stripMarkerSection(project, name) {
  const p = path.join(project, name)
  if (!fs.existsSync(p) || !fs.statSync(p).isFile()) return false
  let text
  try {
    text = fs.readFileSync(p, 'utf-8')
  } catch {
    return false
  }
  if (!new RegExp(MARKER_SECTION_RE.source).test(text)) return false
  const stripped = text.replace(MARKER_SECTION_RE, '').replace(MARKER_LINE_RE, '').replace(/\n{3,}/g, '\n\n')
  fs.writeFileSync(p, `${stripped.trimEnd()}\n`, 'utf-8')
  return true
}

export function instructionHasForeignContent(project, name) {
  const p = path.join(project, name)
  if (!fs.existsSync(p) || !fs.statSync(p).isFile()) return false
  try {
    const text = fs.readFileSync(p, 'utf-8')
    const residual = text.replace(MARKER_SECTION_RE, '').replace(MARKER_LINE_RE, '').trim()
    return Boolean(residual)
  } catch {
    return true
  }
}

export function dropFullInstruction(project, name, removed) {
  if (instructionHasForeignContent(project, name)) {
    const stripped = stripMarkerSection(project, name)
    removed.push(stripped ? `${name}(已剥标记段,保留用户内容)` : `${name}(保留:含自有内容)`)
    console.log(`   ⚠ ${name} 含插件标记段之外的自有内容，已保留文件未整删。`)
  } else {
    fs.unlinkSync(path.join(project, name))
    removed.push(name)
  }
}

export function loadStamp(project) {
  return readJson(path.join(project, STAMP_V3))
}

export function saveStamp(project, data) {
  fs.writeFileSync(path.join(project, STAMP_V3), JSON.stringify(data, null, 2), 'utf-8')
}

export function pruneStamp(project, stamp) {
  stamp.files = (stamp.files || []).filter((f) => fs.existsSync(path.join(project, f)))
  const nextInst = {}
  for (const [n, a] of Object.entries(stamp.instruction_files || {})) {
    if (a !== 'skipped' && fs.existsSync(path.join(project, n))) nextInst[n] = a
  }
  stamp.instruction_files = nextInst
}

export function cleanupEmptyDirs(project) {
  for (const rel of OUR_DIR_CANDIDATES) {
    const d = path.join(project, rel)
    try {
      if (fs.existsSync(d) && fs.statSync(d).isDirectory() && fs.readdirSync(d).length === 0) {
        fs.rmdirSync(d)
      }
    } catch {
      /* ignore */
    }
  }
}
