import fs from "node:fs";
import path from "node:path";
const PLACES = ["map", "site", "room"];
const NEIGHBOURS = process.env.BOARDS_NEIGHBOURS || "";
const neighbours = () => NEIGHBOURS ? JSON.parse(fs.readFileSync(path.join(NEIGHBOURS, "list.json"), "utf8")) : [];
const FIELDS = ["ground", "colours", "shape"];
const COLOUR = { violet: "violet", purple: "violet", lilac: "violet", lavender: "violet", blue: "blue", turquoise: "blue", azure: "blue", cyan: "blue", green: "green", gold: "gold", yellow: "gold", orange: "orange", red: "red", pink: "pink", black: "black", brown: "brown", beige: "brown", grey: "grey" };
const FILL = new Set("white pale dark deep giant big huge large long tall round over under from into and the of on in at to its one two half high up out near wide open flat all".split(" "));
const SAME = { slab: "tile", paving: "tile", floor: "tile", marble: "tile", turf: "grass", lawn: "grass", pitch: "grass", wisteria: "blossom", flower: "blossom", petal: "blossom", bloom: "blossom", halo: "ring", loop: "ring", curling: "wave" };
const parts = (text) => String(text || "").toLowerCase().split(/[^a-z]+/).filter(Boolean);
const head = (field, text) => field === "colours" ? [parts(text).map((w) => COLOUR[w]).find(Boolean) || "white"] : parts(String(text || "").split(/,| with /)[0]).map((w) => w.replace(/(?<=[a-z]{3})s$/, "")).map((w) => SAME[w] || w).filter((w) => w.length > 2 && !FILL.has(w) && !COLOUR[w]);
const alike = (a, b) => FIELDS.filter((f) => {
    const x = new Set(head(f, a[f]));
    return head(f, b[f]).some((w) => x.has(w));
});
function nearFaults(spec) {
    const list = spec.designs.filter((d) => !d.out), missing = list.filter((d) => FIELDS.some((f) => !d[f]));
    if (missing.length) return [`design ${missing.map((d) => d.id).join(", ")}: write "ground", "colours" and "shape" in a few words; they must differ inside the board and from the places you have:
${neighbours().map((n) => `    ${n.id} ${n.place}: ${n.ground} | ${n.colours} | ${n.shape}`).join("\n")}`];
    const bad = [];
    list.forEach((a, i) => list.slice(i + 1).forEach((b) => {
        const same = alike(a, b);
        if (same.length > 1) bad.push(`designs ${a.id} and ${b.id} are alike in ${same.join(" and ")}: change one`);
    }));
    const near = list.map((d) => ({ d, n: neighbours().map((n) => ({ n, same: alike(d, n) })).filter((x) => x.same.length > 1).sort((x, y) => y.same.length - x.same.length)[0] })).filter((x) => x.n);
    if (near.length > 1) bad.push(...near.map(({ d, n }) => `design ${d.id} (${d.name}) is near ${n.n.id} ${n.n.place}: same ${n.same.join(" and ")}`), "at most one of the designs may be near a place you have: change ground, colours or main shape of the others");
    return bad;
}
export {
    NEIGHBOURS,
    PLACES,
    alike,
    nearFaults,
    neighbours
};
