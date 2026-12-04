/**
 * 安装、校验、升级与卸载核心流程（对齐 src/drogon_plugin/installer.py）。
 */
import fs from 'node:fs'
import path from 'node:path'
import {
  EXPECTED_HOOK_EVENTS,
  EXPECTED_HOOK_FILES,
  INSTALL_DIR,
  LEGACY_MANIFEST,
  MANIFEST,
  MARKER_BEGIN,
  STAMP_V3,
  asPosix,
  bundledSkillCount,
  cleanupEmptyDirs,
  copyAssets,
  detectBundleLayout,
  dropFullInstruction,
  fileHashes,
  findAssets,
  loadManifest,
  loadStamp,
  pluginVersion,
  pruneStamp,
  readJson,
  reapStaleBackups,
  removeLegacyLayout,
  resolveProjectDir,
  saveStamp,
  skillCount,
  skillsOk,
  staleBackupCandidates,
  stripMarkerSection,
  writeInstructionFile,
} from './fs-ops.mjs'
import { HOSTS, parseHosts, printHints, renderRuleContent } from './hosts.mjs'

function rollbackInstall(project, written, instructionFiles, renames, err) {
  for (const rel of written) {
    const p = path.join(project, rel)
    try {
      fs.rmSync(p, { recursive: true, force: true })
    } catch {
      /* ignore */
    }
  }
  for (const [backup, finalPath] of renames) {
    try {
      if (!fs.existsSync(backup)) continue
      fs.rmSync(finalPath, { recursive: true, force: true })
      fs.renameSync(backup, finalPath)
    } catch {
      console.error(`⚠ 回滚时无法恢复 ${finalPath}，旧内容保留在备份: ${backup}`)
    }
  }
  for (const [name, action] of Object.entries(instructionFiles)) {
    try {
      if (action === 'full') fs.rmSync(path.join(project, name), { force: true })
      else if (action === 'marker') stripMarkerSection(project, name)
    } catch {
      /* ignore */
    }
  }
  cleanupEmptyDirs(project)
  console.error(`❌ 安装中途失败,已回滚本次写入:${err.message || err}`)
}

export function cmdInstall(args, pkgVersion) {
  let project
  let hosts
  let srcRoot
  try {
    project = resolveProjectDir(args)
    hosts = parseHosts(args.host)
    srcRoot = findAssets()
  } catch (e) {
    console.error(`❌ ${e.message}`)
    return 1
  }

  const reaped = reapStaleBackups(project)
  if (reaped) console.log(`   ♻️  已回收 ${reaped} 处陈旧安装备份(*.old-<pid>)`)

  const force = Boolean(args.forceAgents)
  const written = []
  const instructionFiles = {}
  const agentsSrc = path.join(srcRoot, 'AGENTS.md')
  const agentsMd = fs.existsSync(agentsSrc) ? fs.readFileSync(agentsSrc, 'utf-8') : ''

  const installedHosts = []
  const renames = []
  const rollbackExtra = []

  try {
    for (const host of hosts) {
      const conf = HOSTS[host]
      const kind = conf.kind

      if (kind === 'bundle') {
        const root = path.join(project, INSTALL_DIR)
        if (fs.existsSync(root)) {
          const backup = path.join(project, `${INSTALL_DIR}.old-${process.pid}`)
          fs.rmSync(backup, { recursive: true, force: true })
          fs.renameSync(root, backup)
          renames.push([backup, root])
        }
        rollbackExtra.push(INSTALL_DIR)
        const count = copyAssets(srcRoot, root)
        const stampV2 = {
          source: 'npm:drogon-skills',
          cli_version: pkgVersion,
          plugin_version: pluginVersion(root) || pkgVersion,
          files: count,
          hashes: fileHashes(root, new Set([MANIFEST])),
        }
        fs.writeFileSync(path.join(root, MANIFEST), JSON.stringify(stampV2, null, 2), 'utf-8')
        installedHosts.push('claude', 'zcode')
        continue
      }

      if (kind.startsWith('skills')) {
        const skillsSrc = path.join(srcRoot, 'skills')
        const destBase = path.join(project, conf.skills_dir)
        fs.mkdirSync(destBase, { recursive: true })
        let n = 0
        for (const entry of fs.readdirSync(skillsSrc, { withFileTypes: true }).sort((a, b) => a.name.localeCompare(b.name))) {
          if (!entry.isDirectory()) continue
          const dest = path.join(destBase, entry.name)
          const rel = asPosix(path.relative(project, dest))
          if (!written.includes(rel)) written.push(rel)
          if (fs.existsSync(dest)) {
            const bak = path.join(destBase, `${entry.name}.old-${process.pid}`)
            fs.rmSync(bak, { recursive: true, force: true })
            fs.renameSync(dest, bak)
            renames.push([bak, dest])
          }
          fs.cpSync(path.join(skillsSrc, entry.name), dest, { recursive: true })
          n++
        }
        console.log(`   [${host}] 技能 ${n} 个 → ${conf.skills_dir}`)
      }

      if (kind.includes('rulefile')) {
        const rf = path.join(project, conf.rule_file)
        fs.mkdirSync(path.dirname(rf), { recursive: true })
        fs.writeFileSync(rf, renderRuleContent(conf.rule_format || 'cursor_mdc', agentsMd), 'utf-8')
        const rel = asPosix(path.relative(project, rf))
        if (!written.includes(rel)) written.push(rel)
        console.log(`   [${host}] 规则 → ${conf.rule_file}`)
      }

      if (kind.includes('instruction')) {
        const name = conf.file
        if (!agentsMd) {
          console.log(`   [${host}] ⚠ 资产缺 AGENTS.md,跳过 ${name}`)
          continue
        }
        const action = writeInstructionFile(project, name, agentsMd, force)
        const rank = { full: 3, marker: 2, skipped: 1 }
        if ((rank[action] || 0) >= (rank[instructionFiles[name]] || 0)) {
          instructionFiles[name] = action
        }
        if (action === 'skipped') {
          console.log(`   [${host}] ⚠ ${name} 已存在,未改动(项目自有文件不受触碰)。可用 --force-agents 追加标记段`)
        } else {
          console.log(`   [${host}] 规则 → ${name}(${action})`)
        }
      }

      installedHosts.push(host)
    }
  } catch (e) {
    rollbackInstall(project, [...written, ...rollbackExtra], instructionFiles, renames, e)
    return 1
  }

  for (const [backup] of renames) {
    fs.rmSync(backup, { recursive: true, force: true })
  }

  const stamp = loadStamp(project)
  const rank = { full: 3, marker: 2, skipped: 1 }
  const mergedInst = { ...(stamp.instruction_files || {}) }
  for (const [name, action] of Object.entries(instructionFiles)) {
    if ((rank[action] || 0) >= (rank[mergedInst[name]] || 0)) mergedInst[name] = action
  }
  const uniqHosts = [...new Set([...(stamp.hosts || []), ...installedHosts])].sort()
  const uniqFiles = [...new Set([...(stamp.files || []), ...written])].sort()
  saveStamp(project, {
    ...stamp,
    version: pkgVersion,
    hosts: uniqHosts,
    files: uniqFiles,
    instruction_files: mergedInst,
  })

  const newlyInstalled = [...new Set(installedHosts)].sort()
  console.log(`✅ 安装完成:宿主 ${newlyInstalled.join(', ')}`)
  printHints(newlyInstalled)
  return 0
}

export function hostArtifactOk(project, conf) {
  const kind = conf.kind
  if (kind === 'bundle') {
    return fs.existsSync(path.join(project, INSTALL_DIR, '.claude-plugin', 'plugin.json'))
  }
  let ok = true
  if (kind.startsWith('skills')) ok = ok && skillsOk(path.join(project, conf.skills_dir))
  if (kind.includes('rulefile')) ok = ok && fs.existsSync(path.join(project, conf.rule_file))
  if (kind.includes('instruction')) {
    const p = path.join(project, conf.file)
    if (!fs.existsSync(p) || !fs.statSync(p).isFile()) ok = false
    else {
      try {
        ok = ok && fs.readFileSync(p, 'utf-8').includes(MARKER_BEGIN)
      } catch {
        ok = false
      }
    }
  }
  return ok
}

function driftProblems(pluginRoot) {
  let recorded = readJson(path.join(pluginRoot, MANIFEST)).hashes
  if (!recorded || typeof recorded !== 'object' || Object.keys(recorded).length === 0) {
    // 0.6.x 及更早 bundle 的清单为旧名,兼容读取;upgrade 重装 bundle 后即换成新名
    recorded = readJson(path.join(pluginRoot, LEGACY_MANIFEST)).hashes
  }
  if (!recorded || typeof recorded !== 'object' || Object.keys(recorded).length === 0) return []
  const current = fileHashes(pluginRoot, new Set([MANIFEST]))
  const problems = []
  const missing = Object.keys(recorded).filter((k) => !(k in current)).sort()
  const modified = Object.keys(recorded).filter((k) => k in current && recorded[k] !== current[k]).sort()
  const added = Object.keys(current).filter((k) => !(k in recorded)).sort()
  if (missing.length) problems.push(`资产缺失 ${missing.length} 个(如 ${missing[0]});可 upgrade 重装`)
  if (modified.length) problems.push(`资产被改动 ${modified.length} 个(如 ${modified[0]});可 upgrade 覆盖`)
  if (added.length) problems.push(`资产目录存在未受管文件 ${added.length} 个(如 ${added[0]})`)
  return problems
}

export function cmdVerify(args) {
  let project
  try {
    project = resolveProjectDir(args)
  } catch (e) {
    console.error(`❌ ${e.message}`)
    return 1
  }

  const problems = []
  const [layout, pluginRoot] = detectBundleLayout(project)
  const stamp = loadStamp(project)

  let manifestVer = '-'
  if (layout === 'v2') {
    try {
      manifestVer = String(loadManifest(pluginRoot).version || '?')
    } catch (e) {
      console.error(`❌ ${e.message}`)
      return 1
    }
    const skillsDir = path.join(pluginRoot, 'skills')
    if (!fs.existsSync(skillsDir)) {
      problems.push('缺少 skills/ 目录')
    } else {
      const bundled = bundledSkillCount()
      if (skillCount(skillsDir) !== bundled) {
        problems.push(`技能数 ${skillCount(skillsDir)} != 随包 ${bundled}`)
      }
      for (const entry of fs.readdirSync(skillsDir, { withFileTypes: true })) {
        if (entry.isDirectory() && !fs.existsSync(path.join(skillsDir, entry.name, 'SKILL.md'))) {
          problems.push(`技能 ${entry.name} 缺少 SKILL.md`)
        }
      }
    }
    for (const f of EXPECTED_HOOK_FILES) {
      if (!fs.existsSync(path.join(pluginRoot, 'hooks', f))) problems.push(`缺少 hooks/${f}`)
    }
    const hooksJson = path.join(pluginRoot, 'hooks', 'hooks.json')
    if (fs.existsSync(hooksJson)) {
      const nEvents = Object.keys(readJson(hooksJson).hooks || {}).length
      if (nEvents !== EXPECTED_HOOK_EVENTS) problems.push(`hooks 事件数 ${nEvents} != 预期 ${EXPECTED_HOOK_EVENTS}`)
    }
    if (!fs.existsSync(path.join(pluginRoot, 'CLAUDE.md'))) problems.push('缺少 CLAUDE.md')
    if (!fs.existsSync(path.join(pluginRoot, '.zcode-plugin', 'plugin.json'))) {
      problems.push('缺少 .zcode-plugin/plugin.json')
    }
    problems.push(...driftProblems(pluginRoot))
  }

  const hostStatus = {}
  for (const [h, c] of Object.entries(HOSTS)) {
    hostStatus[h] = hostArtifactOk(project, c)
  }
  for (const h of stamp.hosts || []) {
    if (h in hostStatus && !hostStatus[h]) {
      problems.push(`宿主 ${h} 已记录安装但产物不完整/不可用,可 upgrade`)
    }
  }

  const entries = Object.entries(hostStatus)
  console.log(`📦 drogon-skills 校验 — ${project}`)
  console.log(`   bundle   : ${layout || '未安装'}(版本 ${manifestVer})`)
  for (let i = 0; i < entries.length; i += 5) {
    const row = entries
      .slice(i, i + 5)
      .map(([h, ok]) => `${h}${ok ? '✅' : '—'}`)
      .join('  ')
    console.log(`${i === 0 ? '   宿主     : ' : '             '}${row}`)
  }
  if (stamp.hosts) {
    console.log(`   安装记录 : v${stamp.version || '?'} · 宿主 ${stamp.hosts.join(', ')}`)
  }

  const stale = staleBackupCandidates(project)
  if (stale.length) {
    console.log(`   ⚠ 残留安装备份: ${stale.slice(0, 3).map((d) => path.basename(d)).join(', ')}`)
  }

  if (!layout && !Object.values(hostStatus).some(Boolean)) {
    console.log('   ❌ 未发现任何插件产物(先运行 install)')
    return 1
  }
  if (problems.length) {
    console.log('   ❌ 发现问题:')
    for (const p of problems) console.log(`      - ${p}`)
    return 1
  }
  console.log('   ✅ 通过(未安装的宿主显示 —,属正常;需要时 install --host <name>)')
  return 0
}

export function cmdUpgrade(args, pkgVersion) {
  let project
  try {
    project = resolveProjectDir(args)
  } catch (e) {
    console.error(`❌ ${e.message}`)
    return 1
  }
  const stamp = loadStamp(project)
  const [layout, pluginRoot] = detectBundleLayout(project)
  const alreadyLatest =
    (stamp.version && stamp.version === pkgVersion) ||
    (layout === 'v2' && pluginVersion(pluginRoot) === pkgVersion)

  if (!args.host) {
    let stamped = (stamp.hosts || []).filter((h) => h in HOSTS)
    if (!stamped.length && layout) stamped = ['claude', 'zcode']
    args.host = stamped.length ? [...new Set(stamped)].sort().join(',') : null
  }
  const rc = cmdInstall(args, pkgVersion)
  if (rc === 0 && alreadyLatest) {
    console.log(`ℹ️  版本 v${pkgVersion} 已是最新（已完成幂等刷新）`)
  }
  return rc
}

function hostsUsingSkillsDir(installed, skillsDir) {
  return new Set(installed.filter((h) => h in HOSTS && HOSTS[h].skills_dir === skillsDir))
}

function hostsUsingInstruction(installed, name) {
  return new Set(installed.filter((h) => h in HOSTS && HOSTS[h].kind.includes('instruction') && HOSTS[h].file === name))
}

const UNINSTALL_ACTIONS = {
  bundle(project, _conf, _stamp, removed) {
    const root = path.join(project, INSTALL_DIR)
    if (fs.existsSync(root)) {
      fs.rmSync(root, { recursive: true, force: true })
      removed.push(INSTALL_DIR)
    }
  },
  skills(project, conf, stamp, removed, removing) {
    const installed = (stamp.hosts || []).filter((h) => h in HOSTS)
    const users = hostsUsingSkillsDir(installed, conf.skills_dir)
    for (const h of removing) users.delete(h)
    if (users.size > 0) return
    const base = path.join(project, conf.skills_dir)
    if (!fs.existsSync(base)) return
    for (const entry of fs.readdirSync(base, { withFileTypes: true })) {
      if (entry.isDirectory() && entry.name.startsWith('drogon-')) {
        const full = path.join(base, entry.name)
        fs.rmSync(full, { recursive: true, force: true })
        removed.push(asPosix(path.relative(project, full)))
      }
    }
  },
  rulefile(project, conf, _stamp, removed) {
    const rf = path.join(project, conf.rule_file)
    if (fs.existsSync(rf) && fs.statSync(rf).isFile()) {
      fs.unlinkSync(rf)
      removed.push(conf.rule_file)
    }
  },
  instruction(project, conf, stamp, removed, removing) {
    const name = conf.file
    const installed = (stamp.hosts || []).filter((h) => h in HOSTS)
    const users = hostsUsingInstruction(installed, name)
    for (const h of removing) users.delete(h)
    if (users.size > 0) return
    const action = (stamp.instruction_files || {})[name]
    if (action === 'full' && fs.existsSync(path.join(project, name))) {
      dropFullInstruction(project, name, removed)
      if (stamp.instruction_files) delete stamp.instruction_files[name]
    } else if (stripMarkerSection(project, name)) {
      if (stamp.instruction_files) delete stamp.instruction_files[name]
      removed.push(`${name}(标记段)`)
    }
  },
}

function expandBundleGroup(hosts) {
  const expanded = [...hosts]
  if (expanded.some((h) => HOSTS[h].kind === 'bundle')) {
    for (const [h, conf] of Object.entries(HOSTS)) {
      if (conf.kind === 'bundle' && !expanded.includes(h)) expanded.push(h)
    }
  }
  return expanded
}

export function cmdUninstall(args) {
  let project
  try {
    project = resolveProjectDir(args)
  } catch (e) {
    console.error(`❌ ${e.message}`)
    return 1
  }

  const stampPath = path.join(project, STAMP_V3)
  let rawStampCorrupt = false
  if (fs.existsSync(stampPath)) {
    try {
      const parsed = JSON.parse(fs.readFileSync(stampPath, 'utf-8'))
      if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) rawStampCorrupt = true
    } catch {
      rawStampCorrupt = true
    }
  }
  if (rawStampCorrupt) {
    console.error('⚠️  检测到损坏的 .drogon-plugin-install.json 安装戳，为保护项目资产已跳过删除。')
    return 0
  }

  const stamp = loadStamp(project)

  if (args.host && args.host !== 'all') {
    let hosts
    try {
      hosts = parseHosts(args.host)
    } catch (e) {
      console.error(`❌ ${e.message}`)
      return 1
    }
    const effective = expandBundleGroup(hosts)
    const removed = []
    for (const host of effective) {
      const conf = HOSTS[host]
      for (const part of conf.kind.split('+')) {
        UNINSTALL_ACTIONS[part](project, conf, stamp, removed, effective)
      }
    }
    stamp.hosts = (stamp.hosts || []).filter((h) => !effective.includes(h))
    cleanupEmptyDirs(project)
    pruneStamp(project, stamp)
    if (
      (stamp.hosts && stamp.hosts.length) ||
      (stamp.files && stamp.files.length) ||
      (stamp.instruction_files && Object.keys(stamp.instruction_files).length)
    ) {
      saveStamp(project, stamp)
    } else {
      fs.rmSync(stampPath, { force: true })
    }
    console.log(removed.length ? `🗑  已按宿主移除 ${removed.length} 项` : 'ℹ️   所选宿主无产物')
    return 0
  }

  // 全量卸载
  const removed = []
  for (const [name, action] of Object.entries(stamp.instruction_files || {})) {
    if (action === 'full' && fs.existsSync(path.join(project, name))) {
      dropFullInstruction(project, name, removed)
    } else if (stripMarkerSection(project, name)) {
      removed.push(`${name}(标记段)`)
    }
  }
  for (const rel of stamp.files || []) {
    const p = path.join(project, rel)
    if (fs.existsSync(p)) {
      fs.rmSync(p, { recursive: true, force: true })
      removed.push(rel)
    }
  }

  const root = path.join(project, INSTALL_DIR)
  if (fs.existsSync(root)) {
    fs.rmSync(root, { recursive: true, force: true })
    removed.push(INSTALL_DIR)
  }
  const [legacyRemoved, skipped] = removeLegacyLayout(project)
  removed.push(...legacyRemoved)

  if (!stamp.hosts) {
    for (const dirRel of [
      '.cursor/skills',
      '.agents/skills',
      '.trae/skills',
      '.qoder/skills',
      '.codebuddy/skills',
      '.windsurf/skills',
      '.github/skills',
      '.cline/skills',
      '.opencode/skills',
      '.kiro/skills',
    ]) {
      const d = path.join(project, dirRel)
      if (!fs.existsSync(d)) continue
      for (const e of fs.readdirSync(d, { withFileTypes: true })) {
        if (e.isDirectory() && e.name.startsWith('drogon-')) {
          fs.rmSync(path.join(d, e.name), { recursive: true, force: true })
          removed.push(`${dirRel}/${e.name}`)
        }
      }
    }
    for (const rf of [
      '.cursor/rules/drogon-plugin.mdc',
      '.agents/rules/drogon-plugin.md',
      '.windsurf/rules/drogon-plugin.md',
      '.github/instructions/drogon-plugin.instructions.md',
      '.clinerules/drogon-plugin.md',
      '.kiro/steering/drogon-plugin.md',
      '.trae/rules/drogon-plugin.mdc',
    ]) {
      const p = path.join(project, rf)
      if (fs.existsSync(p)) {
        fs.unlinkSync(p)
        removed.push(rf)
      }
    }
    for (const name of ['AGENTS.md', 'GEMINI.md', 'CODEBUDDY.md']) {
      if (stripMarkerSection(project, name)) removed.push(`${name}(标记段)`)
    }
  }

  cleanupEmptyDirs(project)
  fs.rmSync(stampPath, { force: true })

  if (removed.length) {
    console.log(`🗑  已从 ${project} 移除 ${removed.length} 项`)
    for (const s of skipped) console.log(`   ⚠️  跳过 ${s}`)
  } else {
    console.log(`ℹ️   未在 ${project} 发现插件资产`)
  }
  return 0
}
