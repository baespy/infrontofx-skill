#!/usr/bin/env node
// Property-level diff of two local HTML pages (computed style + box), for repairing a page that must match an
// existing one (port, restyle, refactor). In one trial it fixed 20 of 20 seeded defects, against 14 of 20 with screenshot + odiff.
//   node dom-diff.mjs <reference.html> <result.html> [WIDTHxHEIGHT]     exit 0 same, 1 differs, 2 bad use
// shortcut: nodes are matched by document order, so added or removed elements are reported as a count, not aligned.
import { createRequire } from 'node:module'
import { pathToFileURL } from 'node:url'
import path from 'node:path'

// playwright-core: `npm install playwright-core` in this folder (or your project), or set PLAYWRIGHT_CORE to its folder
function need(name, envName) {
  for (const id of [process.env[envName], name].filter(Boolean)) {
    for (const from of [import.meta.url, pathToFileURL(path.join(process.cwd(), 'x.js')).href]) {
      try { return createRequire(from).resolve(id) } catch {}
    }
  }
  console.error(`${name} not found: run \`npm install ${name}\`, or set ${envName}`)
  process.exit(2)
}

const [ref, res, size = '1280x800'] = process.argv.slice(2)
const [width, height] = size.split('x').map(Number)
if (!ref || !res || !width || !height) { console.error('usage: dom-diff.mjs <reference.html> <result.html> [WxH]'); process.exit(2) }
const { chromium } = createRequire(import.meta.url)(need('playwright-core', 'PLAYWRIGHT_CORE'))
const PROPS = ['color', 'background-color', 'background-image', 'font-family', 'font-size', 'font-weight', 'line-height', 'letter-spacing', 'text-align',
  ...['top', 'right', 'bottom', 'left'].flatMap((s) => [`padding-${s}`, `margin-${s}`, `border-${s}-width`, `border-${s}-color`]),
  'border-top-left-radius', 'border-top-right-radius', 'border-bottom-left-radius', 'border-bottom-right-radius',
  'row-gap', 'column-gap', 'opacity', 'display', 'justify-content', 'align-items']

const browser = await chromium.launch()
let out = []
try {
  const page = await browser.newPage({ viewport: { width, height }, reducedMotion: 'reduce' })
  await page.route(/^https?:/, (r) => r.abort())
  const measure = async (file) => {
    await page.goto(pathToFileURL(path.resolve(file)).href, { waitUntil: 'load' })
    await page.evaluate(async () => { await document.fonts.ready; document.getAnimations().forEach((a) => { a.pause(); a.currentTime = 0 }) })
    return page.evaluate((props) => [...document.querySelectorAll('body, body *:not(script):not(style)')].map((e) => {
      const cs = getComputedStyle(e), r = e.getBoundingClientRect()
      const cls = typeof e.className === 'string' ? e.className.trim().split(/\s+/).filter(Boolean).join('.') : ''
      return {
        name: e.tagName.toLowerCase() + (e.id ? `#${e.id}` : '') + (cls ? `.${cls}` : ''),
        v: { ...Object.fromEntries(props.map((p) => [p, cs.getPropertyValue(p)])), 'box.x': Math.round(r.x), 'box.y': Math.round(r.y), 'box.w': Math.round(r.width), 'box.h': Math.round(r.height) },
      }
    }), PROPS)
  }
  const a = await measure(ref), b = await measure(res)
  const groups = new Map()
  for (let i = 0; i < Math.min(a.length, b.length); i++) {
    for (const k of Object.keys(a[i].v)) {
      if (a[i].v[k] === b[i].v[k]) continue
      const key = `${b[i].name} | ${k} | reference=${a[i].v[k]} | result=${b[i].v[k]}`
      groups.set(key, (groups.get(key) || 0) + 1)
    }
  }
  // style differences first: box numbers are mostly their effect
  out = [...groups].sort((x, y) => x[0].includes('| box.') - y[0].includes('| box.')).map(([k, n]) => (n > 1 ? `${k} (x${n})` : k))
  if (a.length !== b.length) out.unshift(`element count: reference=${a.length} result=${b.length}`)
} finally { await browser.close() }
console.log(out.length ? out.slice(0, 80).join('\n') + (out.length > 80 ? `\n... ${out.length - 80} more` : '') : 'no difference')
process.exit(out.length ? 1 : 0)
