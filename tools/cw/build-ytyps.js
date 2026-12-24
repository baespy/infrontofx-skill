/*
 * build-ytyps.js — build the ONE server-wide ityp registry (myserver.ityp).
 * Auto-detects sources under [core] + [MOD]; no hardcoded resource list.
 *
 * Included per resource:
 *   - _ytyp_source/**\/*.ytyp            (migrated packs — files no longer streamed)
 *   - stream/**\/*.ytyp IF the manifest registers ytyp (this_is_a_map or DLC_ITYP_REQUEST)
 *     (unregistered packs = name-on-demand ityp streaming e.g. weapon models — must NOT be absorbed)
 * EXCLUDE list: packs whose ytyp override vanilla files by NAME (renaming/absorbing breaks them).
 *
 * Output: [local]/myserver.ityp/stream/myserver_ityp_ALL.ytyp  (verified by MergeYtyp or not written)
 * Usage: node build-ytyps.js
 */
const fs = require('fs');
const path = require('path');
const os = require('os');
const { spawnSync } = require('child_process');

const TOOL = path.join(__dirname, 'MergeYtyp.exe');
const ROOT = process.env.EZ_RESOURCES_LOCAL || '<YOUR_SERVER_RESOURCES>/[local]';
const SCAN_DIRS = ['[core]', '[MOD]'];
const OUT_RES = path.join(ROOT, 'myserver.ityp');
const OUT_FILE = path.join(OUT_RES, 'stream', 'myserver_ityp_ALL.ytyp');
const EXCLUDE = ['bob74_ipl', 'myserver.ityp'];

function findResources(dir, out) {
  let entries;
  try { entries = fs.readdirSync(dir, { withFileTypes: true }); } catch { return out; }
  const isRes = entries.some(e => e.isFile() && (e.name === 'fxmanifest.lua' || e.name === '__resource.lua'));
  if (isRes) { out.push(dir); return out; }
  for (const e of entries) if (e.isDirectory()) findResources(path.join(dir, e.name), out);
  return out;
}

function walkYtyp(dir, out) {
  let entries;
  try { entries = fs.readdirSync(dir, { withFileTypes: true }); } catch { return out; }
  for (const e of entries) {
    const p = path.join(dir, e.name);
    if (e.isDirectory()) walkYtyp(p, out);
    else if (e.name.toLowerCase().endsWith('.ytyp')) out.push(p);
  }
  return out;
}

function manifestRegistersYtyp(res) {
  for (const m of ['fxmanifest.lua', '__resource.lua']) {
    const p = path.join(res, m);
    if (!fs.existsSync(p)) continue;
    const t = fs.readFileSync(p, 'utf8');
    if (/this_is_a_map/i.test(t) || /DLC_ITYP_REQUEST/i.test(t)) return true;
  }
  return false;
}

const resources = [];
for (const d of SCAN_DIRS) findResources(path.join(ROOT, d), resources);

const stage = fs.mkdtempSync(path.join(os.tmpdir(), 'ityp-stage-'));
let nSrc = 0, nLive = 0, packs = 0;
for (const res of resources) {
  const name = path.basename(res);
  if (EXCLUDE.includes(name)) { console.log('EXCLUDE ' + name); continue; }

  const srcFiles = walkYtyp(path.join(res, '_ytyp_source'), []);
  let liveFiles = [];
  if (manifestRegistersYtyp(res)) {
    liveFiles = walkYtyp(path.join(res, 'stream'), []);
    if (liveFiles.length) console.log('LIVE    ' + name + ' (' + liveFiles.length + ' ytyp still streamed — absorbed; migrate to _ytyp_source to drop its own copy)');
  }
  const all = srcFiles.concat(liveFiles);
  if (!all.length) continue;
  packs++;
  const sub = path.join(stage, name.replace(/[^A-Za-z0-9._-]/g, '_'));
  fs.mkdirSync(sub, { recursive: true });
  for (const f of all) {
    let dst = path.join(sub, path.basename(f));
    let i = 1;
    while (fs.existsSync(dst)) dst = path.join(sub, i++ + '_' + path.basename(f));
    fs.copyFileSync(f, dst);
  }
  nSrc += srcFiles.length; nLive += liveFiles.length;
}
console.log('collected: packs=' + packs + ' fromSource=' + nSrc + ' fromLive=' + nLive);
if (nSrc + nLive === 0) { console.log('ABORT: nothing collected'); process.exit(1); }

fs.mkdirSync(path.dirname(OUT_FILE), { recursive: true });
const r = spawnSync(TOOL, [stage, OUT_FILE, 'myserver_ityp_ALL'], { encoding: 'utf8' });
process.stdout.write(r.stdout || '');
process.stderr.write(r.stderr || '');
fs.rmSync(stage, { recursive: true, force: true });
process.exit(r.status === 0 ? 0 : 1);
