// node prompts.mjs <spec.json> [--only 2,3] [--as-is]
// Writes one prompt file per picture into <board>/prompts/ from the blocks in blocks.mjs, after refusing words that are
// known to come out wrong and designs that look alike. Give each file and its reference pictures to your image model,
// save the result under the name the file says, then run board.mjs.
import fs from 'node:fs'
import path from 'node:path'
import { clock, readSpec } from './common.mjs'
import { KINDS, REDO, REFUSE, SECOND } from './blocks.mjs'
import { PLACES, nearFaults } from './near.mjs'

export function plan(spec, d) {
  const kind = KINDS[spec.kind]
  const plate = kind.plate && spec.place ? [{ file: spec.place, role: kind.plate.role.replace('{i}', 1) }] : []
  if (kind.plate && !kind.plate.optional && !spec.place) throw new Error(`kind "${spec.kind}" needs "place": the in-game frame that is edited`)
  const own = (d.refs || spec.refs || []).map((r, i) => ({ file: r.file, role: `Image ${plate.length + i + 1}: take only ${r.take}.` }))
  const images = [...plate, ...own].slice(0, 4)
  const roles = images.map((r) => r.role).filter(Boolean).join(' ')
  const words = spec.words?.length ? `The only lettering: ${spec.words.join(', ')}, in clean white bold sans letters, evenly lit, each spelled correctly and shown once. No other text, no logos.` : 'No text, no logos.'
  const look = spec.look ? kind.look.replace(/Brand new and crisp[^.]*\./, spec.look) : kind.look
  const hero = [`${kind.open(spec)} ${roles}`.trim(), `The form: ${d.form?.replace(/^the form( of all \w+)?:\s*/i, '')}`, spec.same, spec.scale, spec.matter && `Materials: ${spec.matter}`, `${look} ${kind.end}`, words].filter(Boolean).join('\n\n')
  const second = typeof spec.second === 'object' ? spec.second.prompt : SECOND[spec.second]?.prompt({ ...spec, ...d })
  return { images, hero, second }
}

// [{name, attach: [files], save, redo, prompt}]
export function tasks(spec, designs) {
  const out = []
  for (const d of designs) {
    const again = SECOND[spec.second]?.redo
    if (d.overview) {
      out.push({ name: `${d.id}b`, attach: [d.overview], save: `${d.id}-second.png`, redo: SECOND.eye.redo, prompt: SECOND.eye.prompt({ ...spec, ...d }) })
    } else {
      const { images, hero, second } = plan(spec, d)
      out.push({ name: `${d.id}a`, attach: images.map((r) => r.file), save: `${d.id}.png`, redo: KINDS[spec.kind].redo, prompt: hero })
      if (second) out.push({ name: `${d.id}b`, attach: [`${d.id}.png`], save: `${d.id}-second.png`, redo: again, prompt: second })
    }
    if (d.close) out.push({ name: `${d.id}c`, attach: [`${d.id}.png`], save: `${d.id}-third.png`, prompt: SECOND.close.prompt({ ...spec, ...d }) })
  }
  return out
}

export function refuse(spec, asIs) {
  const bad = [], kind = KINDS[spec.kind]
  if (!kind) throw new Error(`spec refused:\n- "kind" is one of ${Object.keys(KINDS).join(', ')}; "ui" goes straight to board.mjs`)
  for (const k of ['what', 'scale']) if (!spec[k]) bad.push(`"${k}" is missing${k === 'scale' ? ': the size next to a person, a car or the floor' : ''}`)
  if (typeof spec.second === 'string' && spec.second && !SECOND[spec.second]) bad.push(`"second" is one of ${Object.keys(SECOND).join(', ')}, "" for none, or {label, prompt}`)
  spec.designs.forEach((d) => { if (!d.form && !d.overview) bad.push(`design ${d.id}: "form" is missing`) })
  if (!asIs) for (const [where, text] of [['what', spec.what], ['same', spec.same], ['matter', spec.matter], ...spec.designs.map((d) => [`design ${d.id}`, d.form])]) for (const [re, why] of REFUSE) { const hit = String(text || '').match(re); if (hit) bad.push(`${where} says "${hit[0]}": ${why}`) }
  if (kind.eyeFirst && spec.second === 'eye' && !spec.does && !spec.designs.every((d) => d.does)) bad.push('"does" is missing: where the player stands and what they do there (fight, wait, arrive)')
  if (PLACES.includes(spec.kind) && !asIs) bad.push(...nearFaults(spec))
  if (bad.length) throw new Error('spec refused:\n- ' + bad.join('\n- '))
}

function main(args) {
  const spec = readSpec(args.find((a) => a.endsWith('.json')))
  refuse(spec, args.includes('--as-is'))
  const i = args.indexOf('--only'), only = i < 0 ? [] : args[i + 1].split(',').map(Number)
  const list = tasks(spec, spec.designs.filter((d) => !d.out && !d.hero && (!only.length || only.includes(d.id))))
  const dir = `${spec.dir}/prompts`
  fs.mkdirSync(dir, { recursive: true })
  for (const t of list) {
    const head = [`ATTACH, in this order: ${t.attach.length ? t.attach.join(', ') : 'nothing'}`, `SAVE THE RESULT AS: ${t.save} (beside spec.json)`, `ASPECT: ${spec.size}`,
      t.redo && `MAKE IT ONE MORE TIME ONLY IF: ${t.redo}; ${REDO}.`].filter(Boolean).join('\n')
    fs.writeFileSync(path.join(dir, `${t.name}.txt`), `${head}\n\nPROMPT:\n${t.prompt}\n`)
  }
  clock(spec.dir, `prompts: ${list.length} files in ${dir}`)
}

if (import.meta.main) try { main(process.argv.slice(2)) } catch (e) { console.error(e.message); process.exit(1) }
