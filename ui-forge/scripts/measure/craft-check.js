(() => {
    const MIN = window.CRAFT_MIN || (innerWidth <= 768 ? 44 : 32);
    const ctx = document.createElement("canvas").getContext("2d", { willReadFrequently: true });
    const all = (s, r = document) => [...r.querySelectorAll(s)];
    const cs = (e) => getComputedStyle(e);
    const vis = (e) => {
        const r = e.getBoundingClientRect();
        const s = cs(e);
        return r.width > 0 && r.height > 0 && s.visibility !== "hidden" && s.display !== "none" && Number(s.opacity) > 0;
    };
    const parse = (css) => {
        if (!css || css === "transparent") return { r: 0, g: 0, b: 0, a: 0 };
        ctx.clearRect(0, 0, 1, 1);
        ctx.fillStyle = "#010203";
        ctx.fillStyle = css;
        ctx.fillRect(0, 0, 1, 1);
        const d = ctx.getImageData(0, 0, 1, 1).data;
        return { r: d[0], g: d[1], b: d[2], a: d[3] / 255 };
    };
    const lum = (c) => {
        const f = (v) => {
            v /= 255;
            return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4);
        };
        return 0.2126 * f(c.r) + 0.7152 * f(c.g) + 0.0722 * f(c.b);
    };
    const ratio = (a, b) => {
        const x = lum(a), y = lum(b);
        return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05);
    };
    const chromatic = (c) => c.a > 0 && Math.max(c.r, c.g, c.b) - Math.min(c.r, c.g, c.b) >= 40;
    const hue = (c) => {
        const mx = Math.max(c.r, c.g, c.b), mn = Math.min(c.r, c.g, c.b), d = mx - mn;
        let h = mx === c.r ? (c.g - c.b) / d % 6 : mx === c.g ? (c.b - c.r) / d + 2 : (c.r - c.g) / d + 4;
        h = (h * 60 + 360) % 360;
        return Math.round(h / 40);
    };
    const name = (e) => e.tagName.toLowerCase() + (e.id ? "#" + e.id : "") + (typeof e.className === "string" && e.className.trim() ? "." + e.className.trim().split(/\s+/).slice(0, 2).join(".") : "");
    const snip = (e) => name(e) + ' "' + (e.innerText || e.getAttribute("aria-label") || "").trim().replace(/\s+/g, " ").slice(0, 24) + '"';
    const assumed = window.CRAFT_BG ? parse(window.CRAFT_BG) : null;
    let skipped = 0;
    const bgOf = (e) => {
        let n = e;
        const layers = [];
        let hitImage = false;
        while (n && n.nodeType === 1) {
            const s = cs(n);
            const c = parse(s.backgroundColor);
            if (c.a > 0) {
                layers.push(c);
                if (c.a >= 0.99) break;
            }
            if (s.backgroundImage && s.backgroundImage !== "none") {
                hitImage = true;
                break;
            }
            n = n.parentElement;
        }
        let base = { r: 255, g: 255, b: 255 };
        if (hitImage) {
            if (!assumed) return null;
            base = assumed;
        }
        for (let i = layers.length - 1; i >= 0; i--) {
            const l = layers[i];
            base = { r: l.r * l.a + base.r * (1 - l.a), g: l.g * l.a + base.g * (1 - l.a), b: l.b * l.a + base.b * (1 - l.a) };
        }
        return base;
    };
    const out = { R1: [], R2: [], R3: [], R4: [], R5: [], R6: [], R9: [] };
    const clickable = all("button,a[href],[role=button],[role=tab],[role=switch],select,input:not([type=hidden]),[onclick],summary").filter(vis);
    const ownRect = (b) => {
        if (b.matches("input[type=checkbox],input[type=radio]")) {
            const l = b.closest("label");
            if (l) return l.getBoundingClientRect();
        }
        return b.getBoundingClientRect();
    };
    const groupSel = "[role=dialog],dialog,form,[class*=modal],[class*=dlg],[class*=dialog],[class*=toolbar],[class*=actions],[class*=acts],[class*=btns],[class*=buttons]";
    const groups = new Map();
    for (const b of clickable) {
        if (b.tagName === "INPUT" || b.matches("[role=tab],[class*=tab],[class*=chip],[class*=pill]")) continue;
        const c = parse(cs(b).backgroundColor);
        if (c.a > 0.5 && chromatic(c)) {
            const g = b.closest(groupSel) || b.parentElement;
            groups.set(g, [...groups.get(g) || [], b]);
        }
    }
    for (const [g, list] of groups) if (list.length > 1) out.R1.push(name(g) + " has " + list.length + " accent-filled controls: " + list.slice(0, 3).map(snip).join(" | "));
    for (const b of clickable) {
        if (b.tagName === "A" && cs(b).display === "inline") continue;
        const r = ownRect(b);
        if (r.width < MIN || r.height < MIN) out.R2.push(snip(b) + " " + Math.round(r.width) + "x" + Math.round(r.height) + " < " + MIN);
    }
    const leaves = all("body *").filter((e) => vis(e) && [...e.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim()));
    for (const e of leaves) {
        const s = cs(e);
        const fg = parse(s.color);
        const bg = bgOf(e);
        if (fg.a === 1 && fg.r === 0 && fg.g === 0 && fg.b === 0) out.R4.push("text " + snip(e) + " #000000");
        if (e.matches("[disabled],[aria-disabled=true]") || e.closest("[disabled],[aria-disabled=true]")) continue;
        if (!bg) {
            skipped++;
            continue;
        }
        const size = parseFloat(s.fontSize);
        const bold = Number(s.fontWeight) >= 700;
        const large = size >= 24 || size >= 18.67 && bold;
        const eff = { r: fg.r * fg.a + bg.r * (1 - fg.a), g: fg.g * fg.a + bg.g * (1 - fg.a), b: fg.b * fg.a + bg.b * (1 - fg.a) };
        const cr = ratio(eff, bg);
        const need = large ? 3 : 4.5;
        if (cr < need) out.R3.push(snip(e) + " " + cr.toFixed(2) + ":1 < " + need);
    }
    for (const e of all("body, body *").filter(vis)) {
        const r = e.getBoundingClientRect();
        if (r.width < 40 || r.height < 40) continue;
        const c = parse(cs(e).backgroundColor);
        if (c.a === 1 && c.r === 0 && c.g === 0 && c.b === 0) out.R4.push("fill " + name(e) + " #000000");
    }
    const fams = new Map();
    for (const e of leaves) {
        const f = cs(e).fontFamily.split(",")[0].replace(/["']/g, "").trim();
        if (/icon|awesome|symbol|mono|consolas|courier|menlo/i.test(f)) continue;
        fams.set(f, (fams.get(f) || 0) + 1);
    }
    if (fams.size > 2) out.R5.push(fams.size + " families: " + [...fams].map(([k, v]) => k + "(" + v + ")").join(", "));
    const numRe = /^[\s$฿+\-−]?\d[\d,.:]*\s*(%|[KMkm]|บาท|ms|s)?\s*$/;
    const isNum = (t) => numRe.test(t) && !/^\d+(\.\d+){2,}$/.test(t);
    for (const t of all("table,[role=table],[role=grid]").filter(vis)) {
        const rows = t.tagName === "TABLE" ? all("tbody tr", t) : all("[role=row]", t).slice(1);
        const cellsOf = (r) => r.cells ? [...r.cells] : all("[role=cell],[role=gridcell]", r);
        const cols = Math.max(0, ...rows.map((r) => cellsOf(r).length));
        for (let i = 0; i < cols; i++) {
            const cells = rows.map((r) => cellsOf(r)[i]).filter(Boolean);
            const nums = cells.filter((c) => isNum(c.innerText.trim()));
            if (cells.length && nums.length / cells.length >= 0.7) {
                const left = nums.filter((c) => !["right", "end"].includes(cs(c).textAlign));
                if (left.length) out.R6.push(name(t) + " column " + (i + 1) + ": " + left.length + " numeric cells not right-aligned");
                const plain = nums.filter((c) => !/tabular-nums/.test(cs(c).fontVariantNumeric) && !/tnum/.test(cs(c).fontFeatureSettings));
                if (plain.length) out.R6.push(name(t) + " column " + (i + 1) + ": numeric without tabular-nums");
            }
        }
        const tds = rows.flatMap(cellsOf);
        const grid = tds.filter((c) => parseFloat(cs(c).borderLeftWidth) > 0 && c.previousElementSibling || parseFloat(cs(c).borderRightWidth) > 0 && c.nextElementSibling).length;
        if (grid) out.R6.push(name(t) + " has a cell grid (" + grid + " cells with a vertical border)");
        const wrap = tds.filter((c) => {
            const s = cs(c);
            const lh = parseFloat(s.lineHeight) || parseFloat(s.fontSize) * 1.4;
            return c.getBoundingClientRect().height > lh * 1.7 + (parseFloat(s.paddingTop) + parseFloat(s.paddingBottom));
        }).length;
        if (wrap) out.R6.push(name(t) + " has " + wrap + " cells that wrap to two lines (use ellipsis)");
    }
    for (const nav of all("nav,[role=tablist],[role=menu]").filter(vis)) {
        const items = all("a,button,[role=tab],[role=menuitem],li", nav).filter(vis);
        let sel = items.filter((i) => i.matches("[aria-selected=true],[aria-current],[data-state=active],.active,.selected,.is-active"));
        sel = sel.filter((i) => !sel.some((o) => o !== i && i.contains(o)));
        if (items.length > 1 && sel.length === 1) {
            const other = items.find((i) => i !== sel[0] && !sel[0].contains(i) && !i.contains(sel[0]));
            if (other) {
                const a = cs(sel[0]), b = cs(other);
                let cues = 0;
                for (const p of ["backgroundColor", "color", "fontWeight", "borderBottomWidth", "borderBottomColor", "textDecorationLine", "boxShadow"]) if (a[p] !== b[p] && (p !== "borderBottomColor" || parseFloat(a.borderBottomWidth) > 0 || parseFloat(b.borderBottomWidth) > 0)) cues++;
                if (cues < 2) out.R9.push(name(nav) + " selected item differs by " + cues + " cue(s): " + snip(sel[0]));
            }
        }
        const hues = new Set();
        for (const i of items) {
            const c = parse(cs(i).color);
            if (chromatic(c)) hues.add(hue(c));
            for (const g of all("svg,svg *", i)) for (const p of ["fill", "stroke"]) {
                const v = parse(cs(g)[p]);
                if (chromatic(v)) hues.add(hue(v));
            }
        }
        if (hues.size > 2) out.R9.push(name(nav) + " uses " + hues.size + " chromatic hues");
    }
    const counts = {};
    for (const k in out) {
        counts[k] = out[k].length;
        out[k] = out[k].slice(0, 12);
    }
    return JSON.stringify({ min_hit: MIN, skipped_text_over_image: skipped, counts, ...out });
})()
