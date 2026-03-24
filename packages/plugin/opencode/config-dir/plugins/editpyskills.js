import { readFile } from 'node:fs/promises'
import { delimiter, dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { spawn } from 'node:child_process'

const __dirname = dirname(fileURLToPath(import.meta.url))
const BRIDGE_PATH = join(__dirname, '..', 'editpyskills-bridge.json')

async function loadBridge() {
  const raw = await readFile(BRIDGE_PATH, 'utf-8')
  return JSON.parse(raw)
}

function pythonPathForLauncher(bridge) {
  const existing = process.env.PYTHONPATH
  return existing ? [bridge.core_src, existing].join(delimiter) : bridge.core_src
}

function runLauncher(bridge, payload) {
  return new Promise((resolve, reject) => {
    const child = spawn(bridge.python_executable, [bridge.launcher_path], {
      stdio: ['pipe', 'pipe', 'pipe'],
      env: {
        ...process.env,
        PYTHONPATH: pythonPathForLauncher(bridge),
      },
    })

    let stdout = ''
    let stderr = ''

    child.stdout.on('data', (chunk) => {
      stdout += chunk
    })
    child.stderr.on('data', (chunk) => {
      stderr += chunk
    })
    child.on('error', reject)
    child.on('close', (code) => {
      if (code !== 0) {
        reject(new Error(stderr || `launcher exited with code ${code}`))
        return
      }
      try {
        resolve(JSON.parse(stdout))
      } catch (error) {
        reject(error)
      }
    })

    child.stdin.write(JSON.stringify(payload))
    child.stdin.end()
  })
}

export const EditPySkillsPlugin = async () => {
  const bridge = await loadBridge()
  return {
    bridge,
    run(payload) {
      return runLauncher(bridge, payload)
    },
  }
}
