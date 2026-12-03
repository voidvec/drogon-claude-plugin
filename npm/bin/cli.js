#!/usr/bin/env node
/**
 * drogon-claude-plugin — 多宿主 CLI 入口 (npm 发行版，与 PyPI 模块化架构对齐)。
 *
 * 模块化结构:
 *   · lib/hosts.mjs     — 宿主注册表、互斥规则、官方规则模板渲染与启用指引
 *   · lib/fs-ops.mjs    — 路径安全护栏、资产复制/哈希、陈旧备份回收、三态指令文件与安装戳
 *   · lib/installer.mjs — install / verify / upgrade / uninstall 核心流程与回滚
 *   · lib/scanner.mjs   — scan 独立 API 违规扫描器
 *   · bin/cli.js        — 参数解析与子命令分发
 */
import { createRequire } from 'node:module'
import { ALL_HOSTS, HOSTS } from '../lib/hosts.mjs'
import { cmdInstall, cmdUninstall, cmdUpgrade, cmdVerify } from '../lib/installer.mjs'
import { cmdScan } from '../lib/scanner.mjs'

const require = createRequire(import.meta.url)
const PKG = require('../package.json')

// 本 CLI 支持的命令(单一来源:dispatch 与 --capabilities 共用,能力契约测试据此比对)。
const COMMANDS = ['install', 'verify', 'upgrade', 'uninstall', 'scan', 'hosts', 'version']

function printUsage() {
  console.log(`drogon-claude-plugin (npm) v${PKG.version}

用法:
  drogon-claude-plugin install   [--target DIR] [--host LIST] [--force-agents]
  drogon-claude-plugin verify    [--target DIR]
  drogon-claude-plugin upgrade   [--target DIR] [--host LIST] [--force-agents]
  drogon-claude-plugin uninstall [--target DIR] [--host LIST]
  drogon-claude-plugin scan      [--target DIR] [--format human|json] [--strict] [PATH...]
  drogon-claude-plugin hosts
  drogon-claude-plugin version`)
}

function parseArgv(argv) {
  const args = {
    command: null,
    target: null,
    host: null,
    forceAgents: false,
    format: 'human',
    strict: false,
    paths: [],
    capabilities: false,
    help: false,
  }

  for (let i = 0; i < argv.length; i++) {
    const tok = argv[i]
    if (tok === '--capabilities') {
      args.capabilities = true
      continue
    }
    if (tok === '-h' || tok === '--help') {
      args.help = true
      continue
    }
    if (tok === '--force-agents') {
      args.forceAgents = true
      continue
    }
    if (tok === '--strict') {
      args.strict = true
      continue
    }
    if (tok === '--target' || tok === '--host' || tok === '--format') {
      const val = argv[i + 1]
      if (val === undefined || val === '' || val.startsWith('-')) {
        console.error(`❌ 用法错误: ${tok} 缺少有效取值`)
        process.exit(2)
      }
      if (tok === '--target') args.target = val
      else if (tok === '--host') args.host = val
      else if (tok === '--format') {
        if (val !== 'human' && val !== 'json') {
          console.error(`❌ 用法错误: --format 仅支持 human 或 json(收到 ${val})`)
          process.exit(2)
        }
        args.format = val
      }
      i++
      continue
    }
    if (tok.startsWith('--target=')) {
      const val = tok.slice('--target='.length)
      if (!val || val.startsWith('-')) {
        console.error('❌ 用法错误: --target 缺少有效取值')
        process.exit(2)
      }
      args.target = val
      continue
    }
    if (tok.startsWith('--host=')) {
      args.host = tok.slice('--host='.length)
      continue
    }
    if (tok.startsWith('--format=')) {
      const val = tok.slice('--format='.length)
      if (val !== 'human' && val !== 'json') {
        console.error(`❌ 用法错误: --format 仅支持 human 或 json(收到 ${val})`)
        process.exit(2)
      }
      args.format = val
      continue
    }
    if (!args.command) {
      args.command = tok
    } else {
      args.paths.push(tok)
    }
  }
  return args
}

function cmdHosts() {
  console.log('支持的宿主(all 为默认互斥集合;opt-in 宿主可经 --host 显式指定):')
  for (const [h, conf] of Object.entries(HOSTS)) {
    const badge = ALL_HOSTS.includes(h) ? '✅ all   ' : '   opt-in'
    console.log(`  ${h.padEnd(15)}${badge}  ${conf.kind}`)
  }
  return 0
}

function cmdVersion() {
  console.log(`drogon-claude-plugin (npm) v${PKG.version} | 内置插件 v${PKG.version}`)
  return 0
}

function main() {
  const args = parseArgv(process.argv.slice(2))
  if (args.capabilities) {
    console.log(JSON.stringify({ cli: 'npm', version: PKG.version, commands: COMMANDS }, null, 2))
    return 0
  }
  if (args.help || !args.command) {
    printUsage()
    return args.help ? 0 : 2
  }
  if (!COMMANDS.includes(args.command)) {
    console.error(`❌ 未知子命令: ${args.command}(可用: ${COMMANDS.join(', ')})`)
    return 2
  }
  switch (args.command) {
    case 'install':
      return cmdInstall(args, PKG.version)
    case 'verify':
      return cmdVerify(args)
    case 'upgrade':
      return cmdUpgrade(args, PKG.version)
    case 'uninstall':
      return cmdUninstall(args)
    case 'scan':
      return cmdScan(args)
    case 'hosts':
      return cmdHosts()
    case 'version':
      return cmdVersion()
    default:
      return 2
  }
}

process.exit(main())
