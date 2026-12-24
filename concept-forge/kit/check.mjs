// node check.mjs <spec.json> "1 no, 2 no, 3 yes, ..." ["what you saw"] ["1 A ice, not tiles; 2 G! same curves"]   writes check.md beside the board and prints the line to send with it.
// The questions live in questions.md (or the file LOOK_RULES names): add a line there whenever a board is sent back.
import fs from 'node:fs'
import path from 'node:path'
import { KIT, clock, readSpec } from './common.mjs'
import { NEIGHBOURS, PLACES, neighbours } from './near.mjs'

export const RULES = process.env.LOOK_RULES || KIT + 'questions.md'

export function questions() {
  const text = fs.readFileSync(RULES, 'utf8')
  const list = [...text.matchAll(/^(\d+)\.\s+(.+)$/gm)].map((m) => ({ n: Number(m[1]), text: m[2] }))
  const yesIsBad = (text.match(/"yes" in ([\d, ]+)/)?.[1].match(/\d+/g) || []).map(Number)
  if (!list.length || !yesIsBad.length) throw new Error('cannot read the questions in ' + RULES)
  return list.map((q) => ({ ...q, bad: yesIsBad.includes(q.n) ? 'yes' : 'no' }))
}

export function ask(spec, small) {
  console.log(`LOOK ONCE at ${small} (the size it is seen at), then answer in one command, 60 seconds:
node ${KIT}check.mjs ${spec.dir}/spec.json "1 no, 2 no, 3 yes, ..." "what you saw"${PLACES.includes(spec.kind) && NEIGHBOURS ? ` "1 A what is different; 2 G! what is the same; ..."
Then look at ${small.replace('-small', '-beside')}: the new designs above, the places you already have below. For each design: which letter does it look like, and what is different at one glance? Put ! behind the letter when it could be mistaken for that place.` : ''}
${questions().map((q) => `${q.n}. [good = ${q.bad === 'yes' ? 'no' : 'yes'}] ${q.text}`).join('\n')}
"-" = does not apply. Something unclear in the small picture: open board.jpg. No screenshots of your own, no second look after a fix of words or sizes.`)
}

export function judge(answers) {
  const given = Object.fromEntries([...answers.matchAll(/(\d+)\s*[:=]?\s*(yes|no|-)/gi)].map((m) => [m[1], m[2].toLowerCase()]))
  return questions().map((q) => ({ ...q, answer: given[q.n] || '?', fault: !given[q.n] || given[q.n] === q.bad }))
}

if (import.meta.main) {
  try {
    const spec = readSpec(process.argv[2])
    const rows = judge(process.argv[3] || ''), faults = rows.filter((r) => r.fault), place = PLACES.includes(spec.kind) && NEIGHBOURS !== ''
    // the neighbours: "2 G! same white curves" = design 2 could be mistaken for place G
    const near = (process.argv[5] || '').split(';').map((x) => x.trim().match(/^(\d+)\s+([A-Z-])(!?)\s*(.*)$/)).filter(Boolean).map(([, n, id, mark, why]) => ({ n: Number(n), id, mark, why }))
    const shown = spec.designs.filter((d) => !d.out).length, tooNear = near.filter((x) => x.mark)
    fs.writeFileSync(path.join(spec.dir, 'check.md'), `# Check of ${spec.dir}/board.jpg\nQuestions: ${RULES}\n${rows.map((r) => `${r.n}. ${r.answer}${r.fault ? ' <- FAULT' : ''} | ${r.text}`).join('\n')}\nSeen: ${process.argv[4] || '-'}\n${near.map((x) => `Design ${x.n} beside ${x.id} ${neighbours().find((p) => p.id === x.id)?.place || 'none of them'}: ${x.mark ? 'TOO NEAR, ' : ''}${x.why}`).join('\n')}\n`)
    clock(spec.dir, `check: ${faults.length ? 'faults ' + faults.map((r) => r.n).join(', ') : 'clean'}`)
    if (faults.length) console.log('Fault: put "out": true on that design in the spec and run board.mjs again (10 s). Fewer than 3 left, or the fault is in all of them: paint those again once (prompts.mjs <spec> --only <numbers>). Then send, with what is still wrong in the line.')
    if (place && near.length < shown) { console.log(`NOT READY: say for each of the ${shown} designs which of your places it looks like (board-beside.jpg), as fourth argument: "1 A what is different; 2 G! what is the same"`); process.exit(1) }
    if (tooNear.length > 1) { console.log(`CHANGE FIRST, do not send: designs ${tooNear.map((x) => `${x.n} (like ${x.id})`).join(', ')}. New ground, colours or main shape in the spec, then prompts.mjs <spec> --only ${tooNear.map((x) => x.n).join(',')}`); process.exit(1) }
    console.log(`SEND: ${spec.dir}/board.jpg | ${spec.say}`)
  } catch (e) { console.error(e.message); process.exit(1) }
}
