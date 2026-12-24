import fs from 'node:fs'
import path from 'node:path'
import { createRequire } from 'node:module'
import { fileURLToPath, pathToFileURL } from 'node:url'
import { KINDS } from './blocks.mjs'

export const KIT = path.dirname(fileURLToPath(import.meta.url)).replaceAll('\\', '/') + '/'
export const url = (f) => pathToFileURL(path.resolve(f)).href
export const stamp = () => new Date().toLocaleTimeString('en-GB')

// clock.txt beside the spec: one line per step, so the minutes of every board can be read later
export function clock(dir, text) {
  const line = `${stamp()} ${text}`
  fs.appendFileSync(path.join(dir, 'clock.txt'), line + '\n')
  console.log(line)
}

export function readSpec(file) {
  if (!file || !fs.existsSync(file)) throw new Error('use: node <script> <spec.json>; examples: ' + KIT + 'example-prop.json, example-ui.json')
  const spec = JSON.parse(fs.readFileSync(file, 'utf8'))
  spec.dir = path.dirname(path.resolve(file)).replaceAll('\\', '/')
  spec.size ||= '16:9'
  spec.second ??= KINDS[spec.kind]?.second
  const bad = []
  for (const k of ['title', 'say']) if (!spec[k]) bad.push(`"${k}" is missing`)
  if (!Array.isArray(spec.designs) || spec.designs.length < 2 || spec.designs.length > 6) bad.push('"designs" needs 2 to 6 entries')
  spec.designs?.forEach((d, i) => { for (const k of ['name', 'line']) if (!d[k]) bad.push(`design ${i + 1}: "${k}" is missing`) })
  if (!(spec.pick >= 1 && spec.pick <= spec.designs?.length)) bad.push('"pick" is the number we recommend')
  if (bad.length) throw new Error('spec refused:\n- ' + bad.join('\n- '))
  spec.designs.forEach((d, i) => { d.id = i + 1; d.dir = `${spec.dir}/paint/${i + 1}` })
  return spec
}

// Playwright's own headless Chromium: `npm install playwright-core` and `npx playwright-core install chromium` in this folder,
// or set PLAYWRIGHT_CORE to the folder of an installed playwright-core
export async function browser() {
  const require = createRequire(import.meta.url)
  let pw
  for (const id of [process.env.PLAYWRIGHT_CORE, 'playwright-core', 'playwright'].filter(Boolean)) {
    try { pw = require(id); break } catch {}
  }
  if (!pw) throw new Error('playwright-core not found: run `npm install playwright-core` in ' + KIT + ' or set PLAYWRIGHT_CORE')
  return pw.chromium.launch({ headless: true, args: ['--allow-file-access-from-files'] })
}

// fonts installed on this machine; put your own @font-face in the spec's css to use another
export const FONT = `@font-face{font-family:Board;src:local('Noto Sans Thai'),local('Noto Sans'),local('Leelawadee UI'),local('Segoe UI'),local('Arial')}`
