// axe-core accessibility check of pages (headless). Usage: node axe-check.mjs <url-or-file.html>...
// Exit 0 clean, 2 violations or bad use. Needs: npm install playwright-core axe-core (axe-core is MPL-2.0, used unmodified).
import { createRequire } from 'node:module'
import { pathToFileURL } from 'node:url'
import fs from 'node:fs'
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

if (!process.argv[2]) { console.error('usage: axe-check.mjs <url-or-file.html>...'); process.exit(2) }
const { chromium } = createRequire(import.meta.url)(need('playwright-core', 'PLAYWRIGHT_CORE'))
const axeSrc = fs.readFileSync(need('axe-core/axe.min.js', 'AXE_JS'), 'utf8')
const b = await chromium.launch(); let bad = 0;
for (const a of process.argv.slice(2)) {
  const p = await b.newPage({ viewport: { width: 1280, height: 800 } });
  await p.goto(/^https?:/.test(a) ? a : pathToFileURL(path.resolve(a)).href, { waitUntil: 'load', timeout: 20000 }).catch(e => { console.log(a + '\tnot loaded: ' + e.message.split('\n')[0]); bad++ });
  await p.waitForTimeout(800); await p.addScriptTag({ content: axeSrc });
  const r = await p.evaluate(() => axe.run(document, { resultTypes: ['violations'] }));
  if (r.violations.length) bad++;
  for (const x of r.violations) console.log(`${a}\t${x.impact}\t${x.id}\tn=${x.nodes.length}\t${(x.nodes[0].html || '').slice(0, 80)}`);
  if (!r.violations.length) console.log(`${a}\tclean`);
  await p.close();
}
await b.close(); process.exit(bad ? 2 : 0);
