(() => {
  /* density-check.js: measures clutter on the rendered page; run with page.evaluate(src) or playwright-cli eval.
     Thresholds come from 18 reference screens (Apex, The Finals, Marvel Rivals menus/store/pass/settings)
     and one page a reviewer rejected as cluttered. Returns {counts, limits, fail:[keys], items}.
     No leading comment and no trailing semicolon, so playwright-cli eval "$(cat density-check.js)" works. */
  const L = Object.assign({ D1: 1, D2: 7, D3: 6, D4: 2, D5: 6, D6: 12 }, window.DENSITY_LIMITS || {});
  const vw = innerWidth, vh = innerHeight;
  const vis = (el) => {
    const r = el.getBoundingClientRect(), s = getComputedStyle(el);
    return r.width > 1 && r.height > 1 && r.bottom > 0 && r.right > 0 && r.top < vh && r.left < vw &&
      s.visibility !== 'hidden' && s.display !== 'none' && +s.opacity > 0.05 && !el.closest('[hidden],[aria-hidden=true]');
  };
  // rgb()/rgba() and color(srgb r g b / a) with 0..1 channels (what color-mix() computes to)
  const rgb = (c) => { const m = (c.match(/[\d.]+/g) || []).map(Number); if (!m.length) return [0, 0, 0, 0]; if (/^color\(/.test(c)) m.splice(0, 3, m[0] * 255, m[1] * 255, m[2] * 255); return m; };
  const hsl = ([r, g, b]) => { r /= 255; g /= 255; b /= 255; const mx = Math.max(r, g, b), mn = Math.min(r, g, b), l = (mx + mn) / 2, d = mx - mn;
    return { s: d === 0 ? 0 : d / (1 - Math.abs(2 * l - 1)), l }; };
  // a "loud" fill: opaque and saturated (accent orange, yellow, red CTA); neutral greys/navies are not counted
  const loud = (c) => { const a = rgb(c); if ((a[3] ?? 1) < 0.6) return false; const h = hsl(a); return h.s > 0.55 && h.l > 0.3 && h.l < 0.8; };
  const fillOf = (s) => (s.backgroundImage !== 'none' && /gradient/.test(s.backgroundImage)) ? (s.backgroundImage.match(/rgba?\([^)]+\)/) || [s.backgroundColor])[0] : s.backgroundColor;
  const surface = (s) => { const a = rgb(s.backgroundColor); return (a[3] ?? 1) > 0.04 || (parseFloat(s.borderTopWidth) > 0 && s.borderTopStyle !== 'none' && (rgb(s.borderTopColor)[3] ?? 1) > 0.04); };
  const label = (el) => (el.tagName.toLowerCase() + (el.id ? '#' + el.id : '') + (typeof el.className === 'string' && el.className ? '.' + el.className.trim().split(/\s+/).slice(0, 2).join('.') : '') + ' "' + (el.innerText || '').trim().slice(0, 24) + '"');
  const all = [...document.querySelectorAll('body *')].filter(vis);
  const ctrl = (el) => el.matches('button,a[href],[role=button],input[type=submit],input[type=button]');
  // D1: accent-filled actions in view; a modal open = count inside it only
  const dlg = all.find((el) => el.matches('dialog[open],[role=dialog],[aria-modal=true]'));
  const scope = dlg ? all.filter((el) => dlg.contains(el)) : all;
  const D1 = scope.filter((el) => ctrl(el) && !el.closest('[role=tablist]') && !el.matches('[role=tab],[aria-selected]') && loud(fillOf(getComputedStyle(el))) && el.getBoundingClientRect().width >= 48);
  // D2: largest row of sibling tabs/nav items (role=tab, or >=3 same-tag siblings in a horizontal row inside nav/tablist)
  let D2 = [];
  for (const g of all.filter((el) => el.matches('[role=tablist],nav,[class*=tabs],[class*=subnav]'))) {
    const kids = [...g.querySelectorAll('[role=tab],:scope > a,:scope > button,:scope > * > a,:scope > * > button')].filter(vis);
    if (kids.length < 3) continue;
    const y = kids[0].getBoundingClientRect().top, row = kids.filter((k) => Math.abs(k.getBoundingClientRect().top - y) < 8);
    if (row.length > D2.length) D2 = row;
  }
  // D3: chips/badges: short text in its own small filled/bordered box (status, side, kind tags).
  // shortcut: price tags on store tiles count too; raise DENSITY_LIMITS.D3 on a store grid
  const chip = (el) => { const r = el.getBoundingClientRect(), s = getComputedStyle(el), t = (el.innerText || '').trim();
    return t && t.length <= 18 && r.height >= 10 && r.height <= Math.max(32, parseFloat(s.fontSize) * 2) && r.width <= 200 && surface(s) && !ctrl(el) && !el.querySelector('*:not(b):not(i):not(span):not(svg):not(path):not(img)'); };
  const D3 = all.filter(chip);
  // D4: surfaces nested 3 deep or more (panel > card > box); counts the innermost offenders >= 60x28
  const isSurf = (el) => { const r = el.getBoundingClientRect(); return r.width >= 60 && r.height >= 40 && surface(getComputedStyle(el)) && !ctrl(el); };
  const D4 = all.filter((el) => { if (!isSurf(el)) return false; let n = 0; for (let p = el.parentElement; p && p !== document.body; p = p.parentElement) if (isSurf(p)) n++; return n >= L.D4; });
  // text leaves
  const texts = all.filter((el) => [...el.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim()));
  const sizes = new Map(); for (const el of texts) { const k = Math.round(parseFloat(getComputedStyle(el).fontSize)); sizes.set(k, (sizes.get(k) || 0) + 1); }
  // D5: distinct font sizes (sizes used by >= 2 texts)
  const D5 = [...sizes].filter(([k, n]) => n >= 2 && k >= 8).map(([k]) => k).sort((a, b) => a - b);
  // D6: muted secondary lines (grey text > 3 chars, not chips/controls): the sub-lines that restate the obvious
  // D6 reads dark surfaces only: on a light page dark ink (#18181B) also passes muted(), so every line counts.
  const chipSet = new Set(D3);
  const muted = (el) => { const a = rgb(getComputedStyle(el).color), h = hsl(a); return h.s < 0.35 && h.l < 0.72 && (a[3] ?? 1) > 0.3; };
  const D6 = texts.filter((el) => muted(el) && !chipSet.has(el) && !chipSet.has(el.parentElement) && !ctrl(el) && (el.innerText || '').trim().length > 3);
  const words = texts.reduce((n, el) => n + ((el.innerText || '').trim().split(/\s+/).filter(Boolean).length), 0);
  const counts = { D1: D1.length, D2: D2.length, D3: D3.length, D4: D4.length, D5: D5.length, D6: D6.length, words };
  const fail = ['D1', 'D2', 'D3', 'D5', 'D6'].filter((k) => counts[k] > L[k]).concat(counts.D4 > 0 ? ['D4'] : []);
  return JSON.stringify({ href: location.href.split('/').pop(), nodes: all.length, counts, limits: L, fail, sizes: D5,
    items: { D1: D1.map(label), D2: D2.map(label), D3: D3.slice(0, 12).map(label), D4: D4.slice(0, 8).map(label), D6: D6.slice(0, 12).map(label) } });
})()
