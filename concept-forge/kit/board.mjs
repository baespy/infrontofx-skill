// node board.mjs <spec.json>   lays out board.jpg (under 3 MB) and board-small.jpg beside the spec.
// Text is large enough to read on a phone 400 px wide. One page, one screenshot.
// Pictures expected beside the spec: <n>.png, and optionally <n>-second.png, <n>-third.png, <n>-parts.json.
import fs from 'node:fs'
import path from 'node:path'
import { FONT, KIT, browser, clock, readSpec, url } from './common.mjs'
import { KINDS, SECOND } from './blocks.mjs'
import { ask } from './check.mjs'
import { NEIGHBOURS, PLACES, neighbours } from './near.mjs'

// labels on the board: spec "lang": "en" for English, Thai otherwise
const WORDS = {
  th: { full: 'เต็มจอ', above: 'จากบนฟ้า', close: 'ดูใกล้ๆ', pick: 'แนะนำ', night: 'ตอนกลางคืน', mock: 'ตัวอย่าง ยังไม่ได้ลงเกม', sketch: 'ภาพแบบร่าง ยังไม่ใช่ภาพในเกม', missing: (n) => `อีก ${n} แบบวาดไม่ทัน` },
  en: { full: 'full screen', above: 'from above', close: 'close up', pick: 'our pick', night: 'at night', mock: 'mock-up, not in the game yet', sketch: 'concept picture, not a game capture', missing: (n) => `${n} more not finished` },
}
const words = (spec) => WORDS[spec.lang] || WORDS.th

const esc = (t) => String(t).replace(/[&<>]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;' })[c])

// UI faults a machine can see
export function lint(html) {
  const css = html.replace(/<!--[\s\S]*?-->/g, '')
  return [
    [/letter-spacing\s*:\s*(?!0(?:[;"}\s]|px|em))/i, 'letter-spacing breaks Thai words apart'],
    [/\p{Extended_Pictographic}/u, 'emoji as decoration'],
    [/border-(left|top)\s*:\s*[2-9]px\s+solid/i, 'one-sided accent bar'],
  ].filter(([re]) => re.test(css)).map(([, why]) => why)
}

// a UI design on its frames: one page per design and shot, shown on the board as a live frame
function uiViews(spec, designs) {
  const shots = (spec.shots?.length ? spec.shots : []).slice(0, 4)
  if (!shots.length) throw new Error('a "ui" spec needs "shots": [{"frame": "day.jpg"}, ...], screenshots at 1904x1042 beside the spec')
  const read = (f) => fs.readFileSync(path.join(spec.dir, f), 'utf8'), shared = spec.css ? read(spec.css) : ''
  const bad = designs.flatMap((d) => (d.html ? lint(read(d.html) + shared) : ['"html" is missing']).map((why) => `design ${d.id} (${d.html}): ${why}`))
  const frames = shots.map((s) => path.resolve(spec.dir, s.frame))
  frames.forEach((f, n) => { if (!fs.existsSync(f)) bad.push('no such frame: ' + shots[n].frame) })
  if (bad.length) throw new Error('design refused:\n- ' + bad.join('\n- '))
  for (const d of designs) {
    const pages = shots.map((shot, n) => {
      const file = `${spec.dir}/page-${d.id}-${n}.html`
      fs.writeFileSync(file, `<!doctype html><html lang="th"><meta charset="utf-8"><style>${FONT}${fs.readFileSync(KIT + 'ui.css', 'utf8')}${shared}</style><body class="${shot.class || ''}" style="background-image:url('${url(frames[n])}')"><main id="stage">${read(d.html)}</main>`)
      return { page: file, label: n ? shot.label : '' }
    })
    d.lead = pages[0]
    d.strip = [{ page: pages[0].page, full: true, label: words(spec).full }, ...pages.slice(1)]
  }
}

function pictureViews(spec, d) {
  const file = (f) => path.resolve(spec.dir, f), have = (f) => (fs.existsSync(f) ? f : '')
  const first = d.hero ? file(d.hero) : have(`${spec.dir}/${d.id}.png`), second = have(`${spec.dir}/${d.id}-second.png`)
  if (!first) throw new Error(`no picture for design ${d.id}`)
  const label = spec.second?.label || SECOND[spec.second]?.label || ''
  // places are judged from the player's eye: that picture is the big one, the one from the air goes into the strip
  const eye = KINDS[spec.kind]?.eyeFirst && spec.second === 'eye' && second
  d.lead = { src: eye || first }
  if (d.views) { d.strip = d.views.map((v) => ({ ...v, src: file(v.src) })); return }
  const third = have(`${spec.dir}/${d.id}-third.png`)
  let boxes = {}
  try { boxes = JSON.parse(fs.readFileSync(`${spec.dir}/${d.id}-parts.json`, 'utf8')) } catch {}
  const parts = (spec.parts || []).map((p, i, all) => ({ src: first, box: boxes[p] || [i * 100 / all.length, 20, (i + 1) * 100 / all.length, 90], label: p }))
  d.strip = [...(eye ? [{ src: first, label: words(spec).above }] : second ? [{ src: second, label }] : []), ...(third ? [{ src: third, label: words(spec).close }] : []), ...parts].slice(0, 6)
  if (d.strip.length < 2) d.strip.push(...(eye ? [[], [54, 8, 96, 50]] : [[3, 30, 47, 76], [53, 30, 97, 76]]).slice(d.strip.length).map((box) => ({ src: eye || first, box, label: words(spec).close })))
}

const show = (v) => (v.page ? `<iframe src="${url(v.page)}"${v.full ? ' data-full' : ''}></iframe>` : `<img src="${url(v.src)}"${v.box ? ` data-box="${v.box}"` : ''}>`)

// runs in the page: fits every close view into its frame, reports what is broken
async function fit() {
  await document.fonts.ready
  const faults = [], notes = []
  await Promise.all([...document.images].map((i) => i.decode().catch(() => faults.push(i.src))))
  for (const i of document.querySelectorAll('img[data-box]')) {
    const [l, t, r, b] = i.dataset.box.split(',').map(Number), p = i.parentElement, nw = i.naturalWidth, nh = i.naturalHeight, a = p.clientWidth / p.clientHeight
    const w = nw * Math.max(0.16, Math.min((r - l) / 100, p.clientWidth / document.querySelector('.lead').clientWidth / 1.5)), h = w / a
    const x = Math.max(0, Math.min(nw - w, (l + r) / 200 * nw - w / 2)), y = Math.max(0, Math.min(nh - h, (t + b) / 200 * nh - h / 2)), k = p.clientWidth / w
    i.style.cssText = `object-fit:fill;width:${nw * k}px;height:${nh * k}px;left:${-x * k}px;top:${-y * k}px`
  }
  const W = 1904, H = 1042, frames = [...document.querySelectorAll('iframe')]
  for (const f of frames) {
    const doc = f.contentDocument, seen = (e) => e.getClientRects().length
    await doc.fonts.ready
    for (const i of doc.images) await i.decode().catch(() => faults.push(i.src))
    const all = [...doc.querySelectorAll('#stage > :not(style):not(script)')].filter(seen).map((e) => (e.querySelector('[data-it]') || e).getBoundingClientRect()).filter((r) => r.width)
    if (!all.length) { faults.push('nothing visible in ' + f.src); continue }
    f.b = { l: Math.min(...all.map((r) => r.left)), t: Math.min(...all.map((r) => r.top)), r: Math.max(...all.map((r) => r.right)), b: Math.max(...all.map((r) => r.bottom)) }
    if (f.b.l < 0 || f.b.t < 0 || f.b.r > W || f.b.b > H) notes.push('runs out of the screen: ' + f.src)
    const tiny = [...doc.querySelectorAll('#stage *')].filter((e) => seen(e) && [...e.childNodes].some((c) => c.nodeType === 3 && c.data.trim()) && parseFloat(getComputedStyle(e).fontSize) < 13)
    if (tiny.length) notes.push(`text under 13 px, hard to read in the game: ${tiny[0].textContent.trim().slice(0, 24)} in ${f.src}`)
  }
  // one zoom for all designs, the widest decides; wider than 60 % of the screen = the whole screen is shown
  const boxes = frames.filter((f) => f.b), lead = (f) => !f.closest('.in')
  const need = (list) => Math.max(...list.map(({ b }) => Math.max(b.r - b.l + 90, (b.b - b.t + 60) * W / H)))
  const wide = { true: need(boxes.filter(lead)), false: need(boxes.filter((f) => !lead(f) && f.dataset.full === undefined)) }
  for (const f of boxes) {
    const all = wide[lead(f)], w = f.dataset.full !== undefined || all > W * 0.6 ? W : Math.max(440, all), h = w * H / W, k = f.parentElement.clientWidth / w
    const x = Math.max(0, Math.min(W - w, (f.b.l + f.b.r - w) / 2)), y = Math.max(0, Math.min(H - h, (f.b.t + f.b.b - h) / 2))
    f.style.transform = `scale(${k}) translate(${-x}px,${-y}px)`
  }
  await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)))
  return { faults, notes: [...new Set(notes)], tall: document.documentElement.scrollHeight }
}

export async function layout(spec, missing = []) {
  const cells = spec.designs.filter((d) => !d.out && !missing.includes(d.id)), pick = cells.find((d) => d.id === spec.pick)
  if (cells.length < 2) throw new Error('fewer than two designs have a picture: no board')
  if (spec.kind === 'ui') uiViews(spec, cells); else cells.forEach((d) => pictureViews(spec, d))
  if (cells.length < spec.designs.length) console.log(`NUMBERS MOVED: ${cells.map((d, i) => `${i + 1} = ${d.name}`).join(', ')}; correct "say"${pick ? '' : ' and "pick", our recommendation is not on the board'}`)
  const note = [spec.note, spec.kind === 'ui' ? words(spec).mock : words(spec).sketch, missing.length ? words(spec).missing(missing.length) : ''].filter(Boolean).join(' · ')
  const page = path.join(spec.dir, 'board.html'), out = path.join(spec.dir, 'board.jpg').replaceAll('\\', '/'), small = out.replace('.jpg', '-small.jpg')
  fs.writeFileSync(page, `<!doctype html><html lang="th"><meta charset="utf-8"><style>${FONT}
*{box-sizing:border-box;margin:0;letter-spacing:0}body{width:2400px;background:#141416;color:#f5f4f7;font-family:Board;font-synthesis:none;padding:44px 48px 48px}
h1{font-size:80px;line-height:1.35;font-weight:600}header p{font-size:42px;line-height:1.5;color:#c4c3c8;margin-bottom:30px}
main{display:grid;grid-template-columns:repeat(4,1fr);gap:56px 40px}figure{grid-column:span 2}figure:last-child:nth-child(odd){grid-column:2/span 2}
.pic{border-radius:14px;overflow:hidden}.pick .pic{box-shadow:0 0 0 10px #8055ef}.pick .n{background:#8055ef;color:#fff}
.v{position:relative;overflow:hidden;aspect-ratio:16/9}.v img{position:absolute;left:0;top:0;width:100%;height:100%;object-fit:cover}.v iframe{position:absolute;left:0;top:0;width:1904px;height:1042px;border:0;transform-origin:0 0}
.n{flex:none;min-width:160px;height:160px;padding:0 28px;background:#fff;color:#141416;font-size:128px;font-weight:700;line-height:154px;text-align:center;border-radius:14px}
.in{display:grid;gap:6px;margin-top:6px}
.in span{position:absolute;left:0;bottom:0;padding:4px 14px;background:rgba(14,13,16,.86);font-size:34px;line-height:1.5;font-weight:500;white-space:nowrap}
.ui .in{background:#242328;gap:0 6px}.ui .in .v{overflow:visible;margin-bottom:60px}.ui .in .v>div{position:absolute;inset:0;overflow:hidden}.ui .in span{bottom:auto;top:100%;background:none;padding:5px 14px;color:#dddce0}
figcaption{display:flex;align-items:center;gap:30px;padding:0 0 22px}b{font-size:66px;line-height:1.3;font-weight:700}em{font-style:normal;font-size:44px;line-height:1.4;font-weight:600;background:#8055ef;color:#fff;border-radius:8px;padding:4px 22px 6px;margin-left:26px;vertical-align:8px;white-space:nowrap}
figcaption p{font-size:46px;line-height:1.45;color:#dddce0;text-wrap:pretty}</style>
<header><h1>${esc(spec.title)}</h1><p>${esc(note)}</p></header><main class="${spec.kind}">${cells.map((d, i) => `<figure class="${d === pick ? 'pick' : ''}"><figcaption><span class="n">${i + 1}</span><div><b>${esc(d.name)}</b>${d === pick ? `<em>${words(spec).pick}</em>` : ''}<p>${esc(d.line)}</p></div></figcaption>
<div class="pic"><div class="v lead">${show(d.lead)}</div><div class="in" style="grid-template-columns:repeat(${d.strip.length > 4 ? 6 : d.strip.length},1fr)">${d.strip.slice(0, 6).map((v, n) => `<div class="v"${d.strip.length > 4 ? ` style="grid-column:span ${d.strip.length === 5 && n > 2 ? 3 : 2}"` : ''}>${v.page ? `<div>${show(v)}</div>` : show(v)}${v.label ? `<span>${esc(v.label)}</span>` : ''}</div>`).join('')}</div></div></figure>`).join('')}</main>`)
  const b = await browser()
  try {
    const tab = await b.newPage({ viewport: { width: 2400, height: 400 } })
    await tab.goto(url(page), { timeout: 90000 })
    const { faults, notes, tall } = await tab.evaluate(fit)
    if (faults.length) throw new Error('did not load: ' + faults.join(' '))
    for (const n of notes) console.log('WARNING ' + n)
    let quality = 90
    do { await tab.screenshot({ path: out, fullPage: true, type: 'jpeg', quality, timeout: 90000 }); quality -= 8 } while (fs.statSync(out).size > 3e6 && quality > 50)
    await tab.setViewportSize({ width: 1200, height: Math.round(tall / 2) })
    await tab.setContent(`<body style="margin:0"><img src="${url(out)}" style="width:1200px;display:block">`)
    await tab.evaluate(() => document.images[0].decode())
    await tab.screenshot({ path: small, type: 'jpeg', quality: 84 })
    if (PLACES.includes(spec.kind) && NEIGHBOURS) {
      // the new designs above, the places you have below: what looks like what is seen at one glance
      const near = neighbours()
      await tab.setViewportSize({ width: 1300, height: 200 })
      await tab.setContent(`<style>${FONT}*{box-sizing:border-box;margin:0}body{width:1300px;background:#141416;color:#f5f4f7;font:600 20px/1.4 Board;padding:14px}div{display:grid;gap:8px}figure{position:relative}img{width:100%;aspect-ratio:16/9;object-fit:cover;display:block}b{position:absolute;left:0;top:0;padding:2px 12px;background:#fff;color:#141416;font-size:26px}hr{border:0;height:14px}</style>
<div style="grid-template-columns:repeat(${cells.length},1fr)">${cells.map((d, i) => `<figure><img src="${url(d.lead.src)}"><b>${i + 1}</b>${esc(d.name)}</figure>`).join('')}</div><hr><div style="grid-template-columns:repeat(${Math.ceil(near.length / 2)},1fr)">${near.map((n) => `<figure><img src="${url(path.join(NEIGHBOURS, n.file))}"><b>${n.id}</b>${esc(n.place)}</figure>`).join('')}</div>`)
      await tab.evaluate(() => Promise.all([...document.images].map((i) => i.decode())))
      await tab.screenshot({ path: out.replace('.jpg', '-beside.jpg'), type: 'jpeg', quality: 84, fullPage: true })
    }
    clock(spec.dir, `board laid out: ${cells.length} designs, 2400x${tall}, ${(fs.statSync(out).size / 1e6).toFixed(1)} MB`)
    ask(spec, small)
  } finally { await Promise.race([b.close(), new Promise((r) => setTimeout(r, 2000))]) }
}

if (import.meta.main) Promise.resolve().then(() => layout(readSpec(process.argv[2]))).then(() => process.exit(0), (e) => { console.error(e.message); process.exit(1) })
