#!/usr/bin/env node
import { readFileSync, readdirSync, statSync } from "node:fs";
import { extname, join, relative, sep } from "node:path";

class UiScan {
    constructor(argv) {
        this.json = argv.includes("--json");
        this.strict = argv.includes("--strict");
        this.targets = argv.filter((arg) => !arg.startsWith("--"));
        this.skipDirs = new Set(["node_modules", ".git", "_backup", "stream", "fonts", "img", "images", "sounds"]);
        this.webTypes = new Set([".css", ".html", ".js", ".ts", ".jsx", ".tsx", ".vue", ".svelte"]);
        this.layoutProps = /^(width|height|min-width|min-height|max-width|top|left|right|bottom|inset|margin|padding|gap|font-size|line-height|letter-spacing|border-width|grid-template)/;
        this.modernCss = [
            [/:has\(/, ":has() needs Chromium 105"],
            [/@container\b|container-type\s*:/, "container queries need Chromium 105"],
            [/color-mix\(/, "color-mix() needs Chromium 111"],
            [/\bokl(ch|ab)\(/, "oklch()/oklab() need Chromium 111"],
            [/@starting-style/, "@starting-style needs Chromium 117"],
            [/\blinear\(\s*[\d.]/, "linear() easing needs Chromium 113"],
            [/\bsubgrid\b/, "subgrid needs Chromium 117"],
            [/text-wrap\s*:\s*(balance|pretty)/, "text-wrap balance/pretty need Chromium 114/117"],
            [/interpolate-size|calc-size\(/, "interpolate-size needs Chromium 129"],
            [/\b\d+(\.\d+)?[sld]v[hw]\b/, "svh/dvh units need Chromium 108"],
            [/view-transition-name/, "view transitions need Chromium 111"],
        ];
        this.findings = [];
        this.vars = new Map();
        this.css = [];
        this.markup = "";
    }

    walk(target, out = []) {
        const stat = statSync(target);
        if (stat.isFile()) {
            if (this.webTypes.has(extname(target).toLowerCase())) {
                out.push(target);
            }
            return out;
        }
        for (const entry of readdirSync(target, { withFileTypes: true })) {
            if (entry.isDirectory()) {
                if (!this.skipDirs.has(entry.name)) {
                    this.walk(join(target, entry.name), out);
                }
            } else if (this.webTypes.has(extname(entry.name).toLowerCase())) {
                out.push(join(target, entry.name));
            }
        }
        return out;
    }

    isVendor(file) {
        return /\.min\.(js|css)$/.test(file) || /vue\.global|react\.production|jquery|\.config\.(js|ts)$|\.d\.ts$/.test(file) || /[\\/]assets[\\/][^\\/]+[.-][A-Za-z0-9_-]{8,}\.(js|css)$/.test(file);
    }

    add(file, line, severity, rule, message) {
        this.findings.push({ file, line, severity, rule, message });
    }

    lineAt(text, index) {
        let line = 1;
        for (let i = 0; i < index; i++) {
            if (text.charCodeAt(i) === 10) {
                line++;
            }
        }
        return line;
    }

    blank(match) {
        return match.replace(/[^\n]/g, " ");
    }

    parseCss(text, baseLine, file) {
        const src = text.replace(/\/\*[\s\S]*?\*\//g, (m) => this.blank(m));
        const rules = [];
        const stack = [];
        let start = 0;
        let quote = "";
        let depth = 0;
        for (let i = 0; i < src.length; i++) {
            const ch = src[i];
            if (quote) {
                if (ch === "\\") {
                    i++;
                } else if (ch === quote) {
                    quote = "";
                }
                continue;
            }
            if (ch === '"' || ch === "'") {
                quote = ch;
            } else if (ch === "(") {
                depth++;
            } else if (ch === ")") {
                depth--;
            } else if (depth > 0) {
                continue;
            } else if (ch === "{") {
                stack.push({ selector: src.slice(start, i).trim().replace(/\s+/g, " "), decls: [], at: i });
                start = i + 1;
            } else if (ch === ";" || ch === "}") {
                const raw = src.slice(start, i);
                const top = stack[stack.length - 1];
                const colon = raw.indexOf(":");
                if (top && colon > 0) {
                    const lead = raw.length - raw.trimStart().length;
                    top.decls.push({
                        prop: raw.slice(0, colon).trim().toLowerCase(),
                        value: raw.slice(colon + 1).trim(),
                        line: baseLine + this.lineAt(src, start + lead) - 1,
                    });
                } else if (!top && /^\s*@import/.test(raw)) {
                    rules.push({ selector: "@import", decls: [{ prop: "@import", value: raw.trim(), line: baseLine + this.lineAt(src, i) - 1 }], context: [], file });
                }
                start = i + 1;
                if (ch === "}" && stack.length > 0) {
                    const done = stack.pop();
                    rules.push({ selector: done.selector, decls: done.decls, context: stack.map((s) => s.selector), line: baseLine + this.lineAt(src, done.at) - 1, file });
                }
            }
        }
        return rules;
    }

    resolve(value, hops = 0) {
        if (hops > 6) {
            return value;
        }
        return value.replace(/var\(\s*(--[\w-]+)\s*(?:,([^()]*))?\)/g, (match, name, fallback) => {
            if (name === "--px" || name === "--scale-factor") {
                return match;
            }
            const found = this.vars.get(name);
            if (found !== undefined) {
                return this.resolve(found, hops + 1);
            }
            return fallback !== undefined ? fallback.trim() : match;
        });
    }

    color(value) {
        const text = value.trim().toLowerCase();
        const named = { white: [255, 255, 255, 1], black: [0, 0, 0, 1] };
        if (named[text]) {
            return named[text];
        }
        const hex = /^#([0-9a-f]{3,8})$/.exec(text);
        if (hex) {
            let h = hex[1];
            if (h.length <= 4) {
                h = [...h].map((c) => c + c).join("");
            }
            return [parseInt(h.slice(0, 2), 16), parseInt(h.slice(2, 4), 16), parseInt(h.slice(4, 6), 16), h.length === 8 ? parseInt(h.slice(6, 8), 16) / 255 : 1];
        }
        const rgb = /^rgba?\(\s*([\d.]+)[\s,]+([\d.]+)[\s,]+([\d.]+)(?:[\s,/]+([\d.]+)(%)?)?\s*\)$/.exec(text);
        if (rgb) {
            return [Number(rgb[1]), Number(rgb[2]), Number(rgb[3]), rgb[4] === undefined ? 1 : Number(rgb[4]) / (rgb[5] ? 100 : 1)];
        }
        return null;
    }

    colorsIn(value) {
        return [...value.matchAll(/#[0-9a-f]{3,8}\b|rgba?\([^)]*\)/gi)].map((m) => this.color(m[0])).filter(Boolean);
    }

    hsl([r, g, b]) {
        const [x, y, z] = [r / 255, g / 255, b / 255];
        const max = Math.max(x, y, z);
        const min = Math.min(x, y, z);
        const delta = max - min;
        const light = (max + min) / 2;
        if (delta === 0) {
            return [0, 0, light];
        }
        const sat = delta / (1 - Math.abs(2 * light - 1));
        const hue = max === x ? ((y - z) / delta) % 6 : max === y ? (z - x) / delta + 2 : (x - y) / delta + 4;
        return [(hue * 60 + 360) % 360, sat, light];
    }

    over(front, back) {
        return [0, 1, 2].map((i) => front[i] * front[3] + back[i] * (1 - front[3]));
    }

    luminance(rgb) {
        const [r, g, b] = rgb.map((c) => {
            const v = c / 255;
            return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
        });
        return 0.2126 * r + 0.7152 * g + 0.0722 * b;
    }

    contrast(a, b) {
        const [hi, lo] = [this.luminance(a), this.luminance(b)].sort((x, y) => y - x);
        return (hi + 0.05) / (lo + 0.05);
    }

    designPx(value) {
        const scaled = /calc\(\s*([\d.]+)\s*\*\s*var\(--(?:px|scale-factor)\)\s*\)/.exec(value) || /calc\(\s*var\(--(?:px|scale-factor)\)\s*\*\s*([\d.]+)\s*\)/.exec(value);
        if (scaled) {
            return Number(scaled[1]);
        }
        const plain = /^([\d.]+)px$/.exec(value.trim());
        return plain ? Number(plain[1]) : null;
    }

    durations(value) {
        return [...value.matchAll(/(^|[\s,])([\d.]+)(ms|s)\b/g)].map((m) => Number(m[2]) * (m[3] === "s" ? 1000 : 1));
    }

    checkRule(rule) {
        const { selector, file, context } = rule;
        const inKeyframes = context.some((c) => /^@(-webkit-)?keyframes/.test(c));
        const inFontFace = /^@font-face/.test(selector);
        const fullScreen = /(^|[\s,])(html|body|#app|#root|#__nuxt)(::?(before|after))?\s*(,|$)|(modal-backdrop|overlay|backdrop|scrim)\b/i.test(selector);
        for (const { prop, value, line } of rule.decls) {
            const flat = this.resolve(value);
            if (prop === "@import" ? /https?:|url\(\s*["']?\/\//.test(value) : /url\(\s*["']?(https?:)?\/\//i.test(value)) {
                this.add(file, line, "error", "remote-asset", "ship fonts and images in the resource; a CDN is blank when it is blocked");
            }
            if (inFontFace || prop.startsWith("--")) {
                continue;
            }
            if (/^(-webkit-)?(backdrop-)?filter$/.test(prop)) {
                const blur = /blur\(\s*(?:calc\(\s*)?([\d.]+)/.exec(flat);
                if (blur && Number(blur[1]) > 0) {
                    if (/backdrop/.test(prop) && fullScreen) {
                        this.add(file, line, "error", "full-screen-blur", "backdrop-filter on a full-screen layer turns the transparent page black in CEF; use TriggerScreenblurFadeIn");
                    } else if (Number(blur[1]) > 16) {
                        this.add(file, line, "warn", "large-blur", `blur ${blur[1]} is expensive in CEF; use a more opaque surface`);
                    }
                }
            }
            if (inKeyframes && this.layoutProps.test(prop)) {
                this.add(file, line, "warn", "layout-motion", `keyframes change ${prop}; animate transform and opacity only`);
            }
            if (/^transition(-property)?$/.test(prop)) {
                if (/(^|[\s,])all\b/.test(flat) || (prop === "transition" && /^[\d.]+m?s\b/.test(flat.trim()))) {
                    this.add(file, line, "warn", "transition-all", "name the properties; `all` also animates layout and late theme changes");
                }
                for (const part of flat.split(/,(?![^(]*\))/)) {
                    const name = part.trim().split(/\s+/)[0];
                    if (this.layoutProps.test(name)) {
                        this.add(file, line, "warn", "layout-motion", `transition on ${name} relayouts every frame; use transform/opacity (max-height only for a one-off collapse)`);
                    }
                }
            }
            if (/^(transition|animation)(-duration)?$/.test(prop) && !/infinite/.test(flat)) {
                const slow = this.durations(flat).filter((ms) => ms > 700);
                if (slow.length > 0) {
                    this.add(file, line, "warn", "slow-motion", `${slow[0]}ms makes a menu feel heavy; open 180-300ms, close 120-180ms`);
                }
            }
            if (/^animation(-iteration-count)?$/.test(prop) && /infinite/.test(flat)) {
                this.add(file, line, "info", "infinite-motion", "must sit inside something that is display: none while closed or idle");
            }
            if (/^border(-left|-right)?$/.test(prop) && /solid|dashed|dotted|double/.test(flat) && !/transparent/.test(flat)) {
                this.add(file, line, "warn", prop === "border" ? "border-line" : "side-stripe", "the house style is borderless; separate layers with surface steps");
            }
            if (/^(box-shadow|text-shadow)$/.test(prop)) {
                const vivid = this.colorsIn(flat).filter((c) => c[3] >= 0.15 && this.hsl(c)[1] > 0.4 && this.hsl(c)[2] > 0.25);
                if (vivid.length > 0) {
                    this.add(file, line, "warn", "colour-glow", "coloured glow reads as a template; use --shadow or a brighter surface");
                }
            }
            if (/gradient\(/.test(flat)) {
                const purple = this.colorsIn(flat).filter((c) => {
                    const [hue, sat] = this.hsl(c);
                    return c[3] > 0.2 && sat > 0.35 && hue >= 235 && hue <= 315;
                });
                if (purple.length > 0) {
                    this.add(file, line, "warn", "purple-gradient", "violet/indigo gradient is off the house palette");
                }
            }
            if (/^(-webkit-)?background-clip$/.test(prop) && /\btext\b/.test(flat)) {
                this.add(file, line, "warn", "gradient-text", "gradient text hides the value; use --text or --red");
            }
            if (prop === "font-size") {
                const size = this.designPx(flat);
                if (size !== null && size < 9.5) {
                    this.add(file, line, "warn", "tiny-text", `${size} on the 1080p artboard is unreadable, Thai most of all; 11+ for information, 9.5+ for eyebrows`);
                }
                if (/\d(vw|vh)\b/.test(flat) || /clamp\(/.test(flat)) {
                    this.add(file, line, "warn", "off-scale", "size with calc(N * var(--px)), not vw/vh/clamp");
                }
            }
            if (!/^(-webkit-)?(mask|background|filter)/.test(prop)) {
                const loose = flat.replace(/calc\((?:[^()]|\((?:[^()]|\([^()]*\))*\))*\)/g, "").match(/(^|[\s,(-])(\d+(?:\.\d+)?)px\b/g) || [];
                const big = loose.map((m) => Number(/([\d.]+)px/.exec(m)[1])).filter((n) => n >= 2 && n < 900);
                if (big.length > 0) {
                    this.add(file, line, "warn", "raw-px", `${big[0]}px does not scale on 1440p/4K; write calc(${big[0]} * var(--px))`);
                }
            }
            if (prop === "color" && !inKeyframes) {
                const colour = this.color(flat);
                const own = rule.decls.some((d) => /^background(-color)?$/.test(d.prop));
                const quiet = /eyebrow|kicker|placeholder|disabled|:disabled|is-out|muted|divider|icon/i.test(selector);
                if (colour && !own && !quiet) {
                    const panel = this.color(this.resolve(this.vars.get("--panel") || "")) || [18, 20, 24, 0.86];
                    const base = this.over(panel, [255, 255, 255]);
                    const ratio = this.contrast(this.over(colour, base), base);
                    if (ratio < 3) {
                        this.add(file, line, "warn", "low-contrast", `${ratio.toFixed(1)}:1 on the panel over a bright sky; information text needs --text2 or stronger`);
                    }
                }
            }
        }
    }

    checkCssFile(file, rules, raw) {
        for (const rule of rules) {
            this.checkRule(rule);
        }
        for (const [re, message] of this.modernCss) {
            const hit = re.exec(raw);
            if (hit) {
                this.add(file, this.lineAt(raw, hit.index), "info", "cef-support", `${message}; older FiveM clients ship 103, keep a fallback or test in game`);
            }
        }
    }

    checkMarkup(file, text) {
        const ext = extname(file).toLowerCase();
        const lines = text.split("\n");
        lines.forEach((line, index) => {
            const ln = index + 1;
            const pictograph = /(?![\u00a9\u00ae\u2122\u2190-\u21ff\u2300-\u23ff\u25a0-\u25ff\u2600-\u26ff\u2700-\u27bf])\p{Extended_Pictographic}/u.exec(line);
            if (pictograph) {
                this.add(file, ln, "warn", "emoji-icon", "emoji look different on every PC; use one local SVG icon set");
            }
            if (/<(div|span|li|p|img)\b[^>]*\s(onclick|@click|on:click|onClick)\s*=/.test(line)) {
                this.add(file, ln, "warn", "fake-button", "clickable element must be <button type=\"button\">");
            }
            if (/<(link|script|img|audio|video|source|iframe)\b[^>]*\s(src|href)\s*=\s*["'](https?:)?\/\//i.test(line)) {
                this.add(file, ln, "error", "remote-asset", "ship fonts, images and scripts in the resource; a CDN is blank when it is blocked");
            }
            if (/\b(lorem ipsum|welcome back|with ease|elevate your|unleash|seamless(ly)?|supercharge|next-level experience)\b/i.test(line)) {
                this.add(file, ln, "warn", "filler-copy", "replace filler with what the player gets or must do");
            }
            if (ext !== ".css" && /(^|[^\w.$])(alert|confirm|prompt)\s*\(\s*["'`]/.test(line)) {
                this.add(file, ln, "error", "browser-dialog", "browser dialogs freeze NUI; build the confirm modal in the page");
            }
        });
        for (const m of text.matchAll(/<button\b(?![^>]*\btype\s*=)[^>]*>/g)) {
            this.add(file, this.lineAt(text, m.index), "warn", "button-type", "add type=\"button\"; the default submits a form and reloads the page");
        }
    }

    checkSet(entry) {
        const css = this.css.map((c) => c.raw).join("\n");
        if (this.css.length === 0) {
            return;
        }
        const hasButtons = /<button\b|createElement\(\s*["']button["']/.test(this.markup);
        if (hasButtons && !/:active/.test(css)) {
            this.add(entry, 1, "warn", "missing-state", "buttons have no :active state (scale(0.97))");
        }
        if (hasButtons && !/:disabled|\[disabled|\.is-disabled|\.disabled/.test(css)) {
            this.add(entry, 1, "warn", "missing-state", "buttons have no :disabled look; busy and not-enough-money need one");
        }
        if (/toLocaleString|Intl\.NumberFormat|\bprice|money|timer|countdown/i.test(this.markup) && !/tabular-nums/.test(css)) {
            this.add(entry, 1, "warn", "jumping-numbers", "money, amounts and timers need font-variant-numeric: tabular-nums");
        }
        const sizes = new Set();
        for (const { rules } of this.css) {
            for (const rule of rules) {
                for (const d of rule.decls) {
                    const size = d.prop === "font-size" ? this.designPx(this.resolve(d.value)) : null;
                    if (size !== null) {
                        sizes.add(size);
                    }
                }
            }
        }
        if (sizes.size > 8) {
            this.add(entry, 1, "info", "type-scale", `${sizes.size} font sizes (${[...sizes].sort((a, b) => a - b).join(", ")}); 5-7 are enough for one window`);
        }
    }

    load(file) {
        const raw = readFileSync(file, "utf8").replace(/\r\n/g, "\n");
        const name = (relative(process.cwd(), file) || file).split(sep).join("/");
        const ext = extname(file).toLowerCase();
        const sheets = [];
        let markup = raw;
        if (ext === ".css") {
            sheets.push([raw, 1]);
            markup = "";
        } else if ([".html", ".vue", ".svelte"].includes(ext)) {
            for (const m of raw.matchAll(/<style\b[^>]*>([\s\S]*?)<\/style>/gi)) {
                sheets.push([m[1], this.lineAt(raw, m.index + m[0].indexOf(">") + 1)]);
            }
            markup = raw.replace(/<style\b[^>]*>[\s\S]*?<\/style>/gi, (m) => this.blank(m));
        }
        for (const [text, line] of sheets) {
            const rules = this.parseCss(text, line, name);
            for (const rule of rules) {
                for (const d of rule.decls) {
                    if (d.prop.startsWith("--") && !this.vars.has(d.prop)) {
                        this.vars.set(d.prop, d.value);
                    }
                }
            }
            this.css.push({ name, raw: "\n".repeat(line - 1) + text, rules });
        }
        this.markup += "\n" + markup;
        return { name, markup };
    }

    run() {
        if (this.targets.length === 0) {
            console.log("usage: node ui-forge/scripts/ui-scan.mjs <html folder or files> [--json] [--strict]");
            return 2;
        }
        const files = this.targets.flatMap((t) => this.walk(t)).filter((f) => !this.isVendor(f));
        const pages = files.map((f) => this.load(f));
        for (const { name, raw, rules } of this.css) {
            this.checkCssFile(name, rules, raw);
        }
        for (const { name, markup } of pages) {
            if (markup) {
                this.checkMarkup(name, markup);
            }
        }
        const entry = pages.find((p) => p.name.endsWith(".html")) || pages[0];
        if (entry) {
            this.checkSet(entry.name);
        }
        return this.report();
    }

    report() {
        const rank = { error: 0, warn: 1, info: 2 };
        this.findings.sort((a, b) => rank[a.severity] - rank[b.severity] || a.file.localeCompare(b.file) || a.line - b.line);
        const count = (s) => this.findings.filter((f) => f.severity === s).length;
        if (this.json) {
            console.log(JSON.stringify({ error: count("error"), warn: count("warn"), info: count("info"), findings: this.findings }, null, 2));
        } else {
            const seen = new Map();
            for (const f of this.findings) {
                const key = f.file + f.rule;
                seen.set(key, (seen.get(key) || 0) + 1);
                if (seen.get(key) <= 5) {
                    console.log(`${f.file}:${f.line} [${f.severity}] ${f.rule} - ${f.message}`);
                }
            }
            for (const [key, total] of seen) {
                if (total > 5) {
                    const f = this.findings.find((x) => x.file + x.rule === key);
                    console.log(`${f.file} [${f.severity}] ${f.rule} - ${total - 5} more`);
                }
            }
            console.log(`UI_SCAN error=${count("error")} warn=${count("warn")} info=${count("info")}`);
        }
        return count("error") > 0 || (this.strict && count("warn") > 0) ? 1 : 0;
    }
}

process.exit(new UiScan(process.argv.slice(2)).run());
