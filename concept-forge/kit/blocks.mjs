// Prompt blocks for prompts.mjs, worded from design boards that were approved and ones that were sent back.
// "look" in a spec replaces the style sentence below.
export const NEW = 'Brand new and crisp: smooth satin surfaces with thin panel joints, full saturated colour, everything sharp.'
const KEEP = 'Do not change the aspect ratio. Change nothing else.'

export const KINDS = {
  // a floating map or any other place that does not exist yet
  map: {
    plate: { optional: true, role: 'Image {i} is a screenshot of the game: use its sea and horizon.' },
    open: (s) => `Generate a wide ${s.size} in-game screenshot of a brand-new game map floating high above GTA V's open sea: ${s.what}.`,
    look: `Light: bright clear midday sun from the left, crisp shadows, deep blue sky with a few white clouds. ${NEW}`,
    end: 'Camera: drone one and a half island-widths in front, half a width up, 35 mm, the whole island and its complete underside inside the frame with sky and sea on every side, level horizon.',
    redo: "the people are taller than a thirtieth of the floor's length; anything stands on the open floor that was not asked for; it shows several islands; the island is cut off by the frame or stands in the sea",
    second: 'eye', eyeFirst: true,
  },
  // an object or a row of objects on a real spot; "place" is a screenshot of that spot with a person in it
  prop: {
    plate: { role: '' },
    open: (s) => `Edit image 1, the in-game screenshot. On the paving add ${s.what}, lit by this scene, with correct contact shadows, completely inside the picture.`,
    look: `Look: a premium AAA game prop, modern and a little ahead of its time, with real depth, fine panel gaps, crisp edges and solid colours; lit parts are evenly lit from inside, clearly bright but without a glow cloud. ${NEW} True real-life size, heavy, it stands straight on the ground in the same daylight as the person.`,
    end: `Keep the person (1.8 m tall), the ground, the plants, the walls, the camera, the framing and the light of image 1. ${KEEP}`,
    redo: 'an object is clearly taller, smaller or fewer than asked, measured against the person; the ground, the walls or the camera of image 1 changed; an object floats or is cut off by the frame',
    second: '',
  },
  // a building or a square on a real block; refs[0] is a frame of that block from the air or from the street
  site: {
    plate: { role: '' },
    open: (s) => `Edit image 1, the in-game screenshot: remove ${s.gone || 'everything that stands on the block now'} and build ${s.what}.`,
    look: `Sunny day as in image 1. ${NEW} Windows are dark neutral glass with lit floors behind. Pavement, kerb and road of the city run up to it and join level.`,
    end: `Keep the surrounding streets, road markings, crossings, neighbouring towers, skyline, camera, framing and light of image 1. ${KEEP}`,
    redo: 'the old buildings still show; people, cars or doors have the wrong size next to the building; the streets or the camera of image 1 changed; a road leads nowhere',
    second: 'eye', eyeFirst: true,
  },
  // an interior
  room: {
    plate: null,
    open: (s) => `Generate a wide ${s.size} in-game screenshot inside a brand-new building in GTA V: ${s.what}.`,
    look: `Daylight from large windows, every lamp a fixture in its place. ${NEW}`,
    end: 'Camera at the eye of a player, 1.7 m above the floor just inside the door, 22 mm, ceiling and floor both visible, everything sharp.',
    redo: 'doors, counters or chairs have the wrong size next to the people; walkways are blocked; the room is dark',
    second: 'eye',
  },
  // a skin, a worn piece or a livery: only the finish or one added piece changes; refs[0] is the thing as it is now
  thing: {
    plate: { role: '' },
    open: (s) => `Edit image 1: ${s.what}.`,
    look: 'Newly made, clean and modern: precise lines, solid colours, each material with its own finish, crisp edges, everything sharp.',
    end: `Keep the silhouette, every other part and proportion, the pose, the camera, the place and the light of image 1. ${KEEP}`,
    redo: 'the shape of the original changed; the added piece floats, clips or hides the face',
    second: 'close',
  },
}

// Faults that made boards come back: worn surfaces (read as old), single cute objects (read as toys), a form that looks
// like another everyday thing, and logos nobody asked for.
export const REDO = 'anything looks old, worn, rusty, stained, cracked or brown-antique; it looks like a small plastic toy or like another everyday thing (a tyre, a cake); there is a logo or any text that was not asked for; a word is misspelled'

// The one second picture of a design, made from its own hero.
export const SECOND = {
  dusk: {
    label: 'ตอนพลบค่ำ',
    prompt: (s) => `Edit image 1, the in-game screenshot: make it dusk, half an hour after sunset, deep blue sky with one last warm band at the horizon. ${s.lights || 'Its own lamps, light lines and lit parts are on'}, clearly bright but without a glow cloud. Hidden floodlights light the whole ground evenly, so the ground is the brightest place and the people are clearly seen. Keep the camera, the framing, every building, the trees, the people, the floor and its colours. ${KEEP}`,
  },
  // A place is judged by what the player standing in it sees: camera at 1.7 m where people fight, wait or arrive;
  // the place fills the upper half, hangs overhead, stands near; the floor has relief.
  eye: {
    label: 'มุมที่คนเล่นเห็น',
    prompt: (s) => `Generate a ${s.size} in-game screenshot of the same place as in image 1, now as the player standing in it sees it: the same design, materials, colours, sun and sky. Third-person game camera, 1.7 m above the ground and 4 m behind a person in a hoodie, long trousers and sneakers, who ${s.does || 'arrives and looks around'}. The surroundings fill the upper half of the picture from edge to edge: the big forms of image 1 stand near and rise far above the person, and the part of them that reaches over the floor hangs overhead.${s.sees ? ' ' + s.sees : ''} Every form belongs to image 1, nothing new hangs in the sky. The floor has real relief, low steps and raised edges that catch the sun. 24 mm, everything sharp. No logos, no interface.`,
    redo: 'the camera looks down from above; the upper half is mostly empty sky; it is not the same place, or something big hangs there that image 1 does not have',
  },
  use: {
    label: 'ตอนยืนใช้',
    prompt: (s) => `Generate a ${s.size} in-game screenshot of the same objects as in image 1: keep their design, colours, words and light exactly. The person from image 1, seen from behind the right shoulder, ${s.does || 'stands at the nearest one and uses it, both hands on it'}. Third-person game camera 1.7 m high, three metres behind, 35 mm, the same ground and walls, clear daylight, everything sharp. No interface.`,
  },
  close: {
    label: 'ดูใกล้ๆ',
    prompt: (s) => typeof s.close === 'string' ? `Generate a ${s.size} in-game screenshot of the same place as in image 1, close up: ${s.close} The same design, materials, colours, sun and sky as image 1, brand new and spotless, everything sharp. No text, no logos, no interface.` : `Generate a ${s.size} close-up of the same thing as in image 1, from half a metre away, where a hand or an eye goes first: the same design, colours and light. An even shadow gap of a few millimetres runs between its parts, edges are rounded, screws are flush, every surface is new and clean. Clear daylight, everything sharp.`,
  },
}

// Words that came out old, toy-like or as an AI look, and what to write. prompts.mjs refuses them in the parts you write.
export const REFUSE = [
  [/\b(concrete|asphalt|cobble\w*|weathered|rust\w*|aged|vintage|antique|rustic|patina|scratch\w*|chipped|faded)\b/i, 'comes out old and stained: write "smooth satin shell, pearl white", "large pale floor slabs with fine joints", "powder-coated steel"'],
  [/\b(toys?|toy-like|miniature|diorama|cute|chibi)\b/i, 'comes out as a small toy: give the real size and the real material'],
  [/\b(neon|hologram\w*|synthwave|cyberpunk|billboard|glowing heart|halo)\b/i, 'the AI look: write the fixture, "a 4 cm warm light strip under the edge"'],
  [/\blogo\b/i, 'no logo unless it was asked for; if it was, put it in "words" or run with --as-is'],
]
