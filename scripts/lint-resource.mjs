#!/usr/bin/env node
import { existsSync, readFileSync, readdirSync, statSync } from "node:fs";
import { dirname, join, relative, resolve, basename, extname, sep } from "node:path";

const SKIP_DIRS = new Set(["node_modules", ".git", ".next", "dist", "vendor", "stream", "fonts", "tests", "launcher-build-worker"]);
const LUA_THIRD_PARTY_EVENTS = /^(pNotify|esx|esx_|1nfx_core|1nfx_lib|mythic_progbar|ox_lib|ox_inventory|txAdmin|chat|baseevents|playerSpawned|onResource|onClientResource|gameEventTriggered|populationPedCreating|entityCreated|entityRemoved|explosionEvent|weaponDamageEvent)/;
const FORBIDDEN_OXLIB = /\blib\.(notify|progressBar|progressCircle|progressActive|cancelProgress|showTextUI|hideTextUI|isTextUIOpen|registerContext|showContext|inputDialog|alertDialog)\b/;
const YIELD_CALL = /\bWait\s*\(|\bCitizen\.Wait\b|\bCitizen\.Await\b|\.await\s*\(|\bAwait\s*\(|\bcoroutine\.yield\b/;
const LOOP_EXIT = /\bWait\s*\(|\bCitizen\.Wait\b|\bAwait\b|\.await\b|\byield\b|\bbreak\b|\breturn\b|\bgoto\b|\berror\s*\(/;
const LIFECYCLE_EVENTS = /^(playerDropped|playerConnecting|playerJoining|onResourceStart|onResourceStop|onResourceStarting|onServerResourceStart|onServerResourceStop|entityCreating|entityCreated|entityRemoved|playerEnteredScope|playerLeftScope|1nfx_core:(playerLoaded|playerDropped|playerSpawnReady|setJob)|esx:(playerLoaded|playerDropped|onPlayerLogout|setJob)|txAdmin:events:.+)$/;
const MONEY_SINK = /^(add|give|set)(account)?(money|cash|bank)$/i;
const ITEM_SINK = /^(add|give)(inventory)?item$/i;
const PERMISSION_WORD = /IsPlayerAceAllowed|IsAdmin|IsStaff|HasPermission|isAdmin|\bGroup\b|\bgroup\b|\bAce\b|\bCan\s*\(/;
const NESTED_SOURCE = /\bfunction\s*\([^)]*\bsource\b[^)]*\)|\blocal\s+source\b/;
const AMOUNT_NAME = /amount|count|qty|quantity|money|cash|price|reward|payout|total|sum|value|coins?\b/i;
const PLAYER_KEY = "src|source|_source|playerId|playerSrc|serverId|targetId|targetSrc|pid";
const ASSET_WAIT = /^\s*while\s+not\s+Has(?:Model|AnimDict|AnimSet|NamedPtfxAsset|PtfxAsset|StreamedTextureDict|WeaponAsset|ScaleformMovie)Loaded\b/;
const SECRET_PATH = /(?:\.server\.|[\\/]server[\\/]|secret|credential|\.env\b|password|webhook)/i;
const NOT_CALLS = new Set(["if", "elseif", "while", "function", "return", "and", "or", "not", "until", "for", "in", "then", "do", "local"]);
const PROJECT = { lua: new Map(), methods: new Map(), cleared: new Map() };

const findings = [];

function add(file, line, severity, rule, message) {
    findings.push({ file, line, severity, rule, message });
}

function walk(target, files = []) {
    const stat = statSync(target);
    if (stat.isFile()) {
        files.push(target);
        return files;
    }
    for (const entry of readdirSync(target)) {
        if (SKIP_DIRS.has(entry)) {
            continue;
        }
        walk(join(target, entry), files);
    }
    return files;
}

function scanLua(src) {
    const comments = new Set();
    let out = "";
    let line = 1;
    let i = 0;
    const n = src.length;
    const longOpen = (at) => /^\[(=*)\[/.exec(src.slice(at, at + 24));
    while (i < n) {
        const c = src[i];
        if (c === "-" && src[i + 1] === "-") {
            comments.add(line);
            const long = longOpen(i + 2);
            if (long) {
                const close = "]" + long[1] + "]";
                const end = src.indexOf(close, i + 2 + long[0].length);
                const stop = end === -1 ? n : end + close.length;
                for (let k = i; k < stop; k++) {
                    if (src[k] === "\n") {
                        line++;
                        comments.add(line);
                        out += "\n";
                    } else {
                        out += " ";
                    }
                }
                i = stop;
                continue;
            }
            while (i < n && src[i] !== "\n") {
                out += " ";
                i++;
            }
            continue;
        }
        if (c === "\"" || c === "'") {
            out += c;
            i++;
            while (i < n && src[i] !== c && src[i] !== "\n") {
                if (src[i] === "\\") {
                    out += "  ";
                    i += 2;
                    continue;
                }
                out += " ";
                i++;
            }
            if (src[i] === c) {
                out += c;
                i++;
            }
            continue;
        }
        if (c === "[") {
            const long = longOpen(i);
            if (long) {
                const close = "]" + long[1] + "]";
                const end = src.indexOf(close, i + long[0].length);
                const stop = end === -1 ? n : end + close.length;
                out += "\"";
                for (let k = i + 1; k < stop - 1; k++) {
                    if (src[k] === "\n") {
                        line++;
                        out += "\n";
                    } else {
                        out += " ";
                    }
                }
                out += "\"";
                i = stop;
                continue;
            }
        }
        if (c === "\n") {
            line++;
        }
        out += c;
        i++;
    }
    return { comments, code: out.split("\n") };
}

function scanWebComments(src, kind) {
    const lines = new Set();
    let line = 1;
    let i = 0;
    const n = src.length;
    while (i < n) {
        const c = src[i];
        if (c === "\n") {
            line++;
            i++;
            continue;
        }
        if (kind !== "css" && (c === "\"" || c === "'" || c === "`") && kind !== "markup") {
            i++;
            while (i < n && src[i] !== c) {
                if (src[i] === "\\") {
                    i++;
                } else if (src[i] === "\n") {
                    line++;
                    if (c !== "`") {
                        break;
                    }
                }
                i++;
            }
            i++;
            continue;
        }
        if (kind === "css" && (c === "\"" || c === "'")) {
            i++;
            while (i < n && src[i] !== c && src[i] !== "\n") {
                i++;
            }
            i++;
            continue;
        }
        if (kind === "css" && src.startsWith("url(", i)) {
            const close = src.indexOf(")", i);
            i = close === -1 ? n : close + 1;
            continue;
        }
        if ((kind === "js" || kind === "css") && c === "/" && src[i + 1] === "*") {
            lines.add(line);
            const end = src.indexOf("*/", i + 2);
            const stop = end === -1 ? n : end + 2;
            for (let k = i; k < stop; k++) {
                if (src[k] === "\n") {
                    line++;
                    lines.add(line);
                }
            }
            i = stop;
            continue;
        }
        if (kind === "js" && c === "/" && src[i + 1] === "/") {
            lines.add(line);
            while (i < n && src[i] !== "\n") {
                i++;
            }
            continue;
        }
        if ((kind === "markup") && src.startsWith("<!--", i)) {
            lines.add(line);
            const end = src.indexOf("-->", i + 4);
            const stop = end === -1 ? n : end + 3;
            for (let k = i; k < stop; k++) {
                if (src[k] === "\n") {
                    line++;
                    lines.add(line);
                }
            }
            i = stop;
            continue;
        }
        i++;
    }
    return lines;
}

function sideOf(rel) {
    const name = basename(rel).toLowerCase();
    const parts = rel.toLowerCase().split(/[\\/]/);
    if (name.startsWith("sv_") || name.includes(".server.") || name === "server.lua" || parts.includes("server")) {
        return "server";
    }
    if (name.startsWith("cl_") || name.includes(".client.") || name === "client.lua" || parts.includes("client")) {
        return "client";
    }
    if (name.startsWith("sh_") || parts.includes("shared")) {
        return "shared";
    }
    return "unknown";
}

function lintBalance(rel, code) {
    let blocks = 0;
    let paren = 0;
    let bracket = 0;
    let brace = 0;
    code.forEach((line, index) => {
        for (const match of line.matchAll(/(?<![.\w:])(function|if|do|repeat|end|until)(?![\w])/g)) {
            blocks += match[1] === "end" || match[1] === "until" ? -1 : 1;
            if (blocks < 0) {
                add(rel, index + 1, "error", "unbalanced-blocks", "end/until without a matching block opener");
                blocks = 0;
            }
        }
        for (const ch of line) {
            if (ch === "(") paren++;
            else if (ch === ")") paren--;
            else if (ch === "[") bracket++;
            else if (ch === "]") bracket--;
            else if (ch === "{") brace++;
            else if (ch === "}") brace--;
        }
    });
    if (blocks !== 0) {
        add(rel, code.length, "error", "unbalanced-blocks", `${blocks} block(s) are not closed (function/if/do/repeat versus end/until)`);
    }
    if (paren !== 0 || bracket !== 0 || brace !== 0) {
        add(rel, code.length, "error", "unbalanced-brackets", `unbalanced () ${paren}, [] ${bracket}, {} ${brace}`);
    }
}

function lintNuiCallback(rel, code, index) {
    const header = code[index];
    const fnAt = header.search(/function\s*\(/);
    if (fnAt < 0) {
        return;
    }
    const params = /^function\s*\(([^)]*)\)/.exec(header.slice(fnAt));
    const name = params ? (params[1].split(",")[1] || "").trim() : "";
    if (!/^[A-Za-z_]\w*$/.test(name)) {
        add(rel, index + 1, "error", "nui-cb", "the RegisterNUICallback handler must take (data, cb) and call cb exactly once");
        return;
    }
    const stack = [];
    const parts = [];
    const returns = [];
    const nested = [];
    let offset = 0;
    let closed = false;
    for (let k = index; k < Math.min(code.length, index + 400) && !closed; k++) {
        const segment = k === index ? header.slice(fnAt) : code[k];
        let cut = segment.length;
        const tokens = /(?<![.\w:])(function|if|do|repeat|end|until|return)(?![\w])/g;
        let match;
        while ((match = tokens.exec(segment))) {
            const word = match[1];
            const at = offset + match.index;
            if (word === "return") {
                if (!stack.slice(1).some((item) => item.word === "function")) {
                    returns.push({ line: k + 1, at, rest: segment.slice(match.index) });
                }
                continue;
            }
            if (word === "end" || word === "until") {
                const top = stack.pop();
                if (top && top.word === "function" && stack.length > 0) {
                    nested.push([top.at, at]);
                }
                if (stack.length === 0) {
                    cut = match.index;
                    closed = true;
                    break;
                }
            } else {
                stack.push({ word, at });
            }
        }
        let text = segment.slice(0, cut);
        if (k === index) {
            text = text.replace(/^function\s*\([^)]*\)/, (head) => " ".repeat(head.length));
        }
        parts.push({ line: k + 1, text, offset });
        offset += text.length + 1;
    }
    const body = parts.map((part) => part.text).join("\n");
    const inNested = (pos) => nested.some(([from, to]) => pos > from && pos < to);
    const lineOf = (pos) => parts.filter((part) => part.offset <= pos).pop().line;
    const ref = new RegExp(`(?<![.\\w:])${name}(?![\\w])`, "g");
    const refs = [...body.matchAll(ref)].map((m) => m.index);
    const calls = refs.filter((pos) => /^\s*\(/.test(body.slice(pos + name.length)));
    const passed = refs.some((pos) => /[(,]\s*$/.test(body.slice(0, pos)) && /^\s*[,)]/.test(body.slice(pos + name.length)));
    const delegated = passed || calls.some(inNested);
    if (calls.length === 0 && !delegated) {
        add(rel, index + 1, "error", "nui-cb", `${name} is never called, so the NUI request never gets an answer`);
        return;
    }
    if (delegated) {
        return;
    }
    for (let i = 1; i < calls.length; i++) {
        const between = body.slice(calls[i - 1], calls[i]);
        const endsPath = /(?<![.\w])return\s*$/.test(body.slice(0, calls[i - 1]));
        if (!endsPath && !/(?<![.\w])(return|else|elseif)(?![\w])/.test(between)) {
            add(rel, lineOf(calls[i]), "error", "nui-cb-twice", `${name} is called twice on the same path; answer the NUI request once`);
        }
    }
    const callOnce = new RegExp(`(?<![.\\w:])${name}\\s*\\(`);
    for (const ret of returns) {
        if (ret.at < calls[0] && !callOnce.test(ret.rest)) {
            add(rel, ret.line, "error", "nui-cb-return", `this return leaves before ${name} is called; use return ${name}(...)`);
        }
    }
}

function escapeRe(text) {
    return text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

function readLua(file) {
    let entry = PROJECT.lua.get(file);
    if (!entry) {
        const src = readFileSync(file, "utf8").replace(/\r\n/g, "\n");
        entry = { src, raw: src.split("\n"), ...scanLua(src) };
        PROJECT.lua.set(file, entry);
    }
    return entry;
}

function rootOf(file, target) {
    const absTarget = resolve(target);
    let dir = dirname(resolve(file));
    for (;;) {
        if (existsSync(join(dir, "fxmanifest.lua"))) {
            return dir;
        }
        const parent = dirname(dir);
        if (dir === absTarget || !dir.startsWith(absTarget) || parent === dir) {
            break;
        }
        dir = parent;
    }
    return statSync(absTarget).isDirectory() ? absTarget : dirname(resolve(file));
}

function readBlock(code, index, from) {
    const stack = [];
    const lines = [];
    for (let k = index; k < Math.min(code.length, index + 800); k++) {
        const segment = k === index ? code[k].slice(from) : code[k];
        let cut = segment.length;
        let closed = false;
        for (const match of segment.matchAll(/(?<![.\w:])(function|if|do|repeat|end|until)(?![\w])/g)) {
            if (match[1] === "end" || match[1] === "until") {
                stack.pop();
                if (stack.length === 0) {
                    cut = match.index;
                    closed = true;
                    break;
                }
            } else {
                stack.push(match[1]);
            }
        }
        lines.push(segment.slice(0, cut));
        if (closed) {
            return { lines, endIndex: k };
        }
    }
    return null;
}

function scanBlocks(code) {
    const starts = [];
    const events = [];
    const stack = [];
    let pendingLoop = false;
    code.forEach((line, index) => {
        starts.push(stack.slice());
        const list = [];
        for (const match of line.matchAll(/(?<![.\w:])(function|if|do|repeat|end|until|for|while)(?![\w])/g)) {
            const word = match[1];
            if (word === "for" || word === "while") {
                pendingLoop = word;
            } else if (word === "end" || word === "until") {
                list.push({ col: match.index, pop: true });
                stack.pop();
            } else {
                const kind = word === "repeat" ? "repeat" : word === "do" && pendingLoop ? pendingLoop : null;
                const item = { word, line: index, col: match.index, loop: Boolean(kind), kind };
                if (word === "do") {
                    pendingLoop = false;
                }
                list.push({ col: match.index, item });
                stack.push(item);
            }
        }
        events.push(list);
    });
    return { starts, events };
}

function loopContext(blocks, code, index, col) {
    const stack = blocks.starts[index].slice();
    for (const event of blocks.events[index]) {
        if (event.col >= col) {
            break;
        }
        if (event.pop) {
            stack.pop();
        } else {
            stack.push(event.item);
        }
    }
    for (let i = stack.length - 1; i >= 0; i--) {
        const item = stack[i];
        if (item.word === "function") {
            return /\bSetInterval\s*\(/.test(code[item.line]) ? "interval" : null;
        }
        if (item.loop) {
            if (item.kind !== "while") {
                return "loop";
            }
            const block = readBlock(code, item.line, item.col);
            const wait = block ? /\bWait\s*\(\s*(\d+)\s*\)/.exec(block.lines.join("\n")) : null;
            return wait && Number(wait[1]) < 10000 ? "loop" : null;
        }
    }
    return null;
}

function splitArgs(text) {
    const parts = [];
    let depth = 0;
    let last = 0;
    for (let i = 0; i < text.length; i++) {
        const ch = text[i];
        if ("({[".includes(ch)) {
            depth++;
        } else if (")}]".includes(ch)) {
            depth--;
        } else if (ch === "," && depth === 0) {
            parts.push(text.slice(last, i).trim());
            last = i + 1;
        }
    }
    const tail = text.slice(last).trim();
    if (tail || parts.length > 0) {
        parts.push(tail);
    }
    return parts;
}

function findCalls(text) {
    const calls = [];
    for (const match of text.matchAll(/([A-Za-z_]\w*)\s*\(/g)) {
        if (NOT_CALLS.has(match[1])) {
            continue;
        }
        let depth = 1;
        let i = match.index + match[0].length;
        const from = i;
        while (i < text.length && depth > 0) {
            if (text[i] === "(") {
                depth++;
            } else if (text[i] === ")") {
                depth--;
            }
            i++;
        }
        calls.push({ name: match[1], args: splitArgs(text.slice(from, i - 1)) });
    }
    return calls;
}

function paramList(text) {
    return text.split(",").map((item) => item.trim()).filter((item) => /^[A-Za-z_]\w*$/.test(item));
}

function indexLua(file, root) {
    const { code } = readLua(file);
    let methods = PROJECT.methods.get(root);
    let cleared = PROJECT.cleared.get(root);
    if (!methods) {
        methods = new Map();
        cleared = new Set();
        PROJECT.methods.set(root, methods);
        PROJECT.cleared.set(root, cleared);
    }
    code.forEach((line, index) => {
        const def = /^function\s+[A-Za-z_]\w*[:.]([A-Za-z_]\w*)\s*\(([^)]*)\)/.exec(line);
        if (def) {
            const block = readBlock(code, index, 0);
            if (block) {
                const body = block.lines.join("\n").replace(/^function[^)]*\)/, "");
                if (!methods.has(def[1])) {
                    methods.set(def[1], []);
                }
                methods.get(def[1]).push({ params: paramList(def[2]), body });
            }
        }
        for (const match of line.matchAll(/([A-Za-z_]\w*)\s*\[[^\]]+\]\s*=\s*nil\b|(?:\.|^\s*)([A-Za-z_]\w*)\s*=\s*(?:nil|\{\s*\})\s*;?\s*$/g)) {
            cleared.add(match[1] || match[2]);
        }
    });
}

function chainRe(names) {
    return `(?<![.\\w:])(?:${names.map(escapeRe).join("|")})(?:\\.\\w+|\\[[^\\]]*\\])*`;
}

function validationForms(atom) {
    return [
        new RegExp(`\\btype\\s*\\(\\s*${atom}\\s*\\)`),
        new RegExp(`\\b(?:tonumber|math\\.(?:floor|ceil|abs|max|min))\\s*\\(\\s*${atom}`),
        new RegExp(`\\blib\\.guard\\.\\w+\\s*\\([^)]*${atom}`),
        new RegExp(`#\\s*${atom}`),
        new RegExp(`\\[\\s*${atom}\\s*\\]`),
        new RegExp(`${atom}\\s*(?:==|~=|<=|>=|<|>|%)`),
        new RegExp(`(?:==|~=|<=|>=|<|>)\\s*${atom}(?![\\w])`),
        new RegExp(`\\bnot\\s+${atom}(?![\\w])`),
        new RegExp(`\\bif\\s+${atom}\\s+then`),
        new RegExp(`${atom}\\s+(?:and|or)\\b`),
        new RegExp(`\\bstring\\.(?:match|find|len|sub)\\s*\\(\\s*${atom}`),
        new RegExp(`${atom}:(?:match|find|len|sub)\\s*\\(`),
    ];
}

function payloadFlow(root, param, body, depth, trail) {
    const flow = { used: false, validated: false, money: false, item: false, unresolved: false };
    const names = new Set([param]);
    for (let pass = 0; pass < 2; pass++) {
        const known = chainRe([...names]);
        const alias = new RegExp(`\\blocal\\s+([A-Za-z_]\\w*)\\s*=\\s*(?:(?:tonumber|tostring|math\\.floor)\\s*\\(\\s*)*${known}\\s*\\)*\\s*(?=\\n|$|;)`, "gm");
        for (const match of body.matchAll(alias)) {
            names.add(match[1]);
        }
    }
    const atom = chainRe([...names]);
    flow.used = new RegExp(atom).test(body);
    if (!flow.used) {
        return flow;
    }
    flow.validated = validationForms(atom).some((form) => form.test(body));
    const whole = new RegExp(`^(?:(?:tonumber|math\\.floor|math\\.abs)\\s*\\(\\s*)*${atom}\\s*\\)*$`);
    const methods = PROJECT.methods.get(root) || new Map();
    for (const call of findCalls(body)) {
        const hit = call.args.findIndex((arg) => whole.test(arg));
        if (hit < 0) {
            continue;
        }
        if (MONEY_SINK.test(call.name) || ITEM_SINK.test(call.name)) {
            if (AMOUNT_NAME.test(call.args[hit])) {
                if (MONEY_SINK.test(call.name)) {
                    flow.money = true;
                } else {
                    flow.item = true;
                }
            }
        } else {
            const defs = methods.get(call.name);
            const key = `${call.name}#${hit}`;
            if (!defs || depth >= 3 || trail.has(key)) {
                flow.unresolved = true;
                continue;
            }
            trail.add(key);
            for (const def of defs) {
                if (!def.params[hit]) {
                    flow.unresolved = true;
                    continue;
                }
                const child = payloadFlow(root, def.params[hit], def.body, depth + 1, trail);
                flow.validated = flow.validated || child.validated;
                flow.money = flow.money || child.money;
                flow.item = flow.item || child.item;
                flow.unresolved = flow.unresolved || child.unresolved;
            }
        }
    }
    return flow;
}

function sqlLiteralJoined(original) {
    for (const literal of original.matchAll(/"(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*'/g)) {
        const inner = literal[0].slice(1, -1);
        if (!/\b(SELECT|UPDATE|INSERT|DELETE|WHERE|FROM|ORDER BY)\b/i.test(inner)) {
            continue;
        }
        const after = original.slice(literal.index + literal[0].length);
        const before = original.slice(0, literal.index);
        const valueAfter = /^\s*\.\.\s*[A-Za-z_(]/.test(after) && /(?:'|=|<|>|\(|,|\bLIKE|\bIN)\s*$/i.test(inner);
        const valueBefore = /[\w)\]]\s*\.\.\s*$/.test(before) && /^\s*['),]/.test(inner);
        if (valueAfter || valueBefore) {
            return true;
        }
    }
    return false;
}

function findHandlers(code, side) {
    const handlers = [];
    if (side !== "server") {
        return handlers;
    }
    code.forEach((line, index) => {
        const reg = /(RegisterNetEvent|RegisterServerEvent|AddEventHandler|RegisterCommand|lib\.callback\.register)\s*\(/.exec(line);
        const fnAt = line.search(/function\s*\(/);
        if (!reg || fnAt < 0 || fnAt < reg.index) {
            return;
        }
        const head = /^function\s*\(([^)]*)\)/.exec(line.slice(fnAt));
        const block = readBlock(code, index, fnAt);
        if (!head || !block) {
            return;
        }
        const body = block.lines.map((text, k) => ({ ln: index + k + 1, text: k === 0 ? text.replace(/^function\s*\([^)]*\)/, "") : text }));
        const tail = /\bend\s*,\s*(true|false)\s*\)/.exec(code[block.endIndex]);
        handlers.push({ kind: reg[1], index, params: head[1], body, restricted: tail ? tail[1] : null, text: body.map((item) => item.text).join("\n") });
    });
    return handlers;
}

function lintMethodSource(rel, code, side) {
    if (side !== "server") {
        return;
    }
    code.forEach((line, index) => {
        const def = /^function\s+[A-Za-z_]\w*[:.][A-Za-z_]\w*\s*\(([^)]*)\)/.exec(line);
        if (!def || paramList(def[1]).includes("source")) {
            return;
        }
        const block = readBlock(code, index, 0);
        if (!block) {
            return;
        }
        const yieldAt = block.lines.findIndex((text) => YIELD_CALL.test(text));
        if (yieldAt < 0 || NESTED_SOURCE.test(block.lines.join("\n"))) {
            return;
        }
        const stale = block.lines.findIndex((text, k) => k > yieldAt && /(?<![.\w:])source(?![\w])(?!\s*=(?!=))/.test(text));
        if (stale >= 0) {
            add(rel, index + stale + 1, "error", "source-after-yield", "source is read after a yield; pass src into the method and use it");
        }
    });
}

function lintHandlers(rel, code, side, root) {
    lintMethodSource(rel, code, side);
    for (const handler of findHandlers(code, side)) {
        const raw = handler.params.split(",").map((item) => item.trim()).filter(Boolean);
        const params = handler.kind === "lib.callback.register" ? raw.slice(1) : raw;
        if (raw.includes("...")) {
            continue;
        }
        const yieldAt = handler.body.findIndex((item) => YIELD_CALL.test(item.text));
        if (yieldAt >= 0 && !raw.includes("source") && !NESTED_SOURCE.test(handler.text)) {
            const stale = handler.body.slice(yieldAt + 1).find((item) => /(?<![.\w:])source(?![\w])(?!\s*=(?!=))/.test(item.text));
            if (stale) {
                add(rel, stale.ln, "error", "source-after-yield", "source is read after a yield; capture local src = source on the first line and use src");
            }
        }
        if (handler.kind === "RegisterCommand") {
            const grants = findCalls(handler.text).some((call) => MONEY_SINK.test(call.name) || ITEM_SINK.test(call.name));
            if (grants && handler.restricted === "false" && !PERMISSION_WORD.test(handler.text)) {
                add(rel, handler.index + 1, "error", "command-no-permission", "command grants money or items with no ACE or permission check; pass true as the restricted argument and check IsPlayerAceAllowed");
            }
            continue;
        }
        if (handler.kind === "AddEventHandler") {
            continue;
        }
        for (const param of params) {
            if (param === "_") {
                continue;
            }
            const flow = payloadFlow(root, param, handler.text, 0, new Set());
            if (!flow.used) {
                continue;
            }
            if (flow.money || (flow.item && !flow.validated)) {
                add(rel, handler.index + 1, "error", "give-client-value", `client value "${param}" reaches a money or item grant; the server must derive the amount and item from its own catalog`);
            } else if (!flow.validated && !flow.unresolved) {
                add(rel, handler.index + 1, "warn", "unvalidated-payload", `client value "${param}" is used without a type, range or registry check`);
            }
        }
    }
}

function lintFlow(rel, code, side, blocks) {
    code.forEach((line, index) => {
        const ln = index + 1;
        const broadcast = /TriggerClientEvent\s*\([^,]+,\s*-1\b/.exec(line);
        if (broadcast && side !== "client") {
            const where = loopContext(blocks, code, index, broadcast.index);
            if (where) {
                add(rel, ln, "warn", "broadcast-in-loop", `TriggerClientEvent to -1 inside a ${where}; each round multiplies by the player count, send only to the players who need it`);
            }
        }
        const players = /\b(GetPlayers|GetActivePlayers)\s*\(/.exec(line);
        if (players && side !== "client") {
            const where = loopContext(blocks, code, index, players.index);
            if (where) {
                add(rel, ln, "warn", "players-poll", `${players[1]}() scanned inside a ${where}; keep a session set updated on join and drop instead of rescanning every round`);
            }
        }
        if (/^\s*while\s+true\s+do\b/.test(line)) {
            const block = readBlock(code, index, line.search(/\bdo\b/));
            if (block && !LOOP_EXIT.test(block.lines.join("\n"))) {
                add(rel, ln, "warn", "loop-no-yield", "while true loop has no Wait, await, break or return; it freezes the runtime");
            }
        }
        if (ASSET_WAIT.test(line)) {
            const block = readBlock(code, index, line.search(/\bdo\b/));
            if (block && !/\bGetGameTimer\b|\bbreak\b|\breturn\b|\berror\s*\(/.test(block.lines.join("\n")) && !/\band\b|\bor\b/.test(line.slice(0, line.search(/\bdo\b/)))) {
                add(rel, ln, "warn", "asset-wait-unbounded", "asset wait has no timeout; a bad hash hangs the thread forever, use lib.requestModel / requestAnimDict with a timeout");
            }
        }
        if (/(?<![.\w:])not\s+[A-Za-z_][\w.]*(?:\[[^\]]*\])*\s*(?:==|~=)/.test(line)) {
            add(rel, ln, "warn", "not-precedence", "not binds tighter than == and ~=; write x ~= value or not (a == b)");
        }
        if (/\bSetHttpHandler\s*\(/.test(line)) {
            add(rel, ln, "warn", "http-handler", "SetHttpHandler is a public internet endpoint; allowlist method and path, bound the body, require a server-held token, rate-limit");
        }
    });
}

function lintPlayerTables(rel, code, side, root) {
    if (side !== "server") {
        return;
    }
    const cleared = PROJECT.cleared.get(root) || new Set();
    const reported = new Set();
    const assign = new RegExp(`((?:[A-Za-z_]\\w*\\.)*)([A-Za-z_]\\w*)\\s*\\[\\s*(?:${PLAYER_KEY})\\s*\\]\\s*=(?!=)\\s*(?!nil\\b)(\\S.*)$`);
    code.forEach((line, index) => {
        const found = assign.exec(line);
        if (!found) {
            return;
        }
        const match = [found[0], found[2]];
        const owner = found[1].split(".")[0];
        const selfCount = new RegExp(`\\b${match[1]}\\s*\\[`).test(found[3]);
        if ((owner && owner !== "self" && !/^[A-Z]/.test(owner)) || selfCount || cleared.has(match[1]) || reported.has(match[1])) {
            return;
        }
        const declared = new RegExp(`\\blocal\\s+(?:[\\w,\\s]*,\\s*)?${match[1]}\\b|\\bfunction[^(\\n]*\\([^)]*\\b${match[1]}\\b[^)]*\\)`);
        if (code.some((other) => declared.test(other))) {
            return;
        }
        reported.add(match[1]);
        add(rel, index + 1, "warn", "player-table-leak", `${match[1]} is keyed by player id but nothing in this resource sets ${match[1]}[...] = nil; clear it on playerDropped`);
    });
}

function lintLua(file, rel, root) {
    const { src, raw, comments, code } = readLua(file);
    const side = sideOf(rel);
    const isManifest = basename(rel).toLowerCase() === "fxmanifest.lua";
    const is1nfxLib = resolve(file).split(/[\\/]/).includes("1nfx_lib");

    for (const lineNo of comments) {
        add(rel, lineNo, "error", "no-comments", "comments are not allowed in produced Lua");
    }

    if (/config[\\/]function[\\/]/i.test(rel)) {
        add(rel, 1, "error", "no-config-function", "config/function is removed; write the logic as methods in core/");
    }

    if (!isManifest) {
        lintBalance(rel, code);
    }

    const definesScriptname = code.some((line) => /^local\s+scriptname\s*=/.test(line));
    const usesScriptname = code.some((line) => /\bscriptname\b/.test(line) && !/^local\s+scriptname\s*=/.test(line));
    if (!isManifest && usesScriptname && !definesScriptname) {
        add(rel, 1, "error", "scriptname-undefined", "scriptname is file-local; define local scriptname = GetCurrentResourceName() in every file that uses it");
    }

    code.forEach((line, index) => {
        const ln = index + 1;
        const original = raw[index] || "";

        if (/^\t+/.test(original)) {
            add(rel, ln, "warn", "indent", "use 4 spaces, not tabs");
        }
        if (/^\s*(else)?if\b.*\bthen\b\s*\S.*\bend\b[\s,)]*$/.test(line)) {
            add(rel, ln, "error", "single-line-if", "write if blocks across multiple lines");
        }
        if (/\bFC\b/.test(line)) {
            add(rel, ln, "error", "no-fc", "the FC table is removed; call the export or event directly inside a module method");
        }
        if (/^local\s+function\b/.test(line)) {
            add(rel, ln, "error", "no-local-function", "no file-level local function; make it a method of the module table");
        }
        if (/^local\s+[A-Z][A-Z0-9_]*\s*=/.test(line)) {
            add(rel, ln, "error", "no-file-constant", "no file-level constants; write the value at the use site or make it a module field");
        }
        const topLocal = /^local\s+(\w+)\s*=\s*(.*)$/.exec(line);
        if (topLocal && topLocal[1] !== "scriptname" && !/^\{/.test(topLocal[2].trim()) && !/^[A-Z][A-Z0-9_]*$/.test(topLocal[1])) {
            add(rel, ln, "warn", "file-local", `file-level local "${topLocal[1]}" is only allowed for scriptname and the module table`);
        }
        if (/^(Config(?:\.\w+)*) = \1 or (\{\}|\d+|"[^"]*"|true|false)\s*$/.test(line)) {
            add(rel, ln, "error", "no-config-guard", "create each Config table once in config/config.lua with plain assignment (Config = {}, Config.General = {}); later files must not repeat X = X or {}");
        }
        const configIf = /^\s*if\s+not\s+(Config(?:\.\w+)*)\s+then\b/.exec(line);
        if (configIf) {
            const cfgTarget = configIf[1];
            const isConfigFile = /^(?:.*[\\/])?config[\\/]/i.test(rel) || /^config\b/i.test(basename(rel));
            const ahead = code.slice(index, index + 4).join("\n");
            const assignsTarget = new RegExp(`(?<![.\\w])${cfgTarget.replace(/\./g, "\\.")}\\s*=(?!=)`).test(ahead);
            if (cfgTarget === "Config" || !/^\s/.test(line) || isConfigFile || assignsTarget) {
                add(rel, ln, "error", "no-config-guard", "create each Config table once in config/config.lua with plain assignment; do not guard with if not Config...");
            }
        }
        if (/^[A-Za-z_]\w*Shared\s*=\s*\{/.test(line) && side !== "shared") {
            add(rel, ln, "error", "no-shared-global", "shared module tables (*Shared = {}) belong in core/sh_*.lua under shared_scripts, never in twin cl_/sv_ files");
        }
        if (/^[A-Za-z_]\w* = [A-Za-z_]\w* or \{\}\s*$/.test(line) && !/^Config/.test(line)) {
            add(rel, ln, "error", "no-global-guard", "no global state tables; keep state as fields of the module table (Module.ServerState / Module.PlayerState)");
        }
        if (/exports\s*\[\s*["']es_extended["']\s*\]|exports\.es_extended/.test(original)) {
            add(rel, ln, "error", "legacy-esx", "load @1nfx_core/imports.lua in the manifest and use the global Core instead of es_extended");
        }
        if (!is1nfxLib && FORBIDDEN_OXLIB.test(line)) {
            add(rel, ln, "error", "forbidden-oxlib", "use the server UI exports (pNotify:SendNotification, 1nfx_processbar, 1nfx_textui) instead of ox_lib UI modules");
        }
        if (/\bRunStaticPlayerMethod\b/.test(line)) {
            add(rel, ln, "error", "non-standard-esx", "use Core.GetPlayerFromId(source) instead of RunStaticPlayerMethod");
        }
        const literalEvent = /(RegisterNetEvent|TriggerServerEvent|TriggerClientEvent|TriggerLatentClientEvent|lib\.callback\.register|lib\.callback\.await|lib\.callback)\s*\(\s*["']([^"']+)["']/.exec(original);
        if (literalEvent && !comments.has(ln) && !LUA_THIRD_PARTY_EVENTS.test(literalEvent[2])) {
            const isCrossResourceListen = literalEvent[1] === "RegisterNetEvent" && /^(1nfx_|1NFX:|IFF:)/.test(literalEvent[2]) && !rel.replace(/\\/g, "/").startsWith(literalEvent[2].split(":")[0] + "/");
            if (!isCrossResourceListen) {
                add(rel, ln, "warn", "event-name", `build event names from scriptname (scriptname .. ":SV:x"), found "${literalEvent[2]}"`);
            }
        }
        if (/scriptname\s*\.\.\s*["']:(?!SV:|CL:)/.test(original) && !comments.has(ln)) {
            add(rel, ln, "warn", "event-side", "event names need a :SV: or :CL: side marker");
        }
        if (/RegisterNetEvent\s*\([^)]*function\s*\(\s*(source|src|playerId|identifier|license|xPlayer)\b/i.test(line)) {
            add(rel, ln, "error", "client-identity", "never accept identity/source from the client; use the implicit source");
        }
        if (/TriggerServerEvent\s*\(.*\b(price|cost|money|reward|balance)\b/i.test(line)) {
            add(rel, ln, "warn", "client-economy", "client should send intent only; compute prices and rewards on the server");
        }
        if (/TriggerLatentClientEvent\s*\([^,]+,\s*-1\b/.test(line)) {
            add(rel, ln, "warn", "latent-broadcast", "latent bandwidth is per target; build an interest set before sending a large payload");
        }
        if (/MySQL\.\w+(\.\w+)?\s*\(\s*["'][^"']*["']\s*\.\./.test(original) || /["'][^"']*\b(SELECT|UPDATE|INSERT|DELETE)\b[^"']*["']\s*\.\./i.test(original) || sqlLiteralJoined(original)) {
            add(rel, ln, "error", "sql-concat", "use ? placeholders instead of string concatenation");
        }
        if (/\bSELECT\s+\*\s+FROM\b/i.test(original) && !comments.has(ln)) {
            add(rel, ln, "warn", "select-star", "select only the columns consumed by the caller");
        }
        if (/ExecuteCommand\s*\(\s*[^"'\s)]/.test(line)) {
            add(rel, ln, "warn", "dynamic-command", "do not pass dynamic strings to ExecuteCommand");
        }
        if (/GetEntityCoords\s*\(\s*PlayerPedId\s*\(\s*\)\s*\)/.test(line)) {
            add(rel, ln, "info", "cache-ped", "prefer cache.ped / cache.coords");
        }
        if (/\bGetGamePool\s*\(/.test(line)) {
            add(rel, ln, "warn", "pool-scan", "avoid generic full-pool sweeps; use owned registries or a measured, infrequent diagnostic path");
        }
        if (/discord(app)?\.com\/api\/webhooks\//i.test(original)) {
            add(rel, ln, "error", "secret", "webhook URL in code; keep it in a server-only config file");
        }
        if (/\bwhile\s+true\s+do\b/.test(line)) {
            const ahead = code.slice(index + 1, index + 5).join("\n");
            if (/\b(Wait|Citizen\.Wait)\s*\(\s*0\s*\)/.test(ahead) && !/\b(Wait|Citizen\.Wait)\s*\(\s*(sleep|wait|delay|interval)/i.test(code.slice(index + 1, index + 30).join("\n"))) {
                add(rel, ln, "warn", "wait-zero", "frame loop at idle; use lib.points/zones or adaptive waits");
            }
        }
        if (/IsPlayerAceAllowed\s*\([^,]+,\s*["']command\./.test(original)) {
            add(rel, ln, "warn", "ace-command-object", "command.<name> is open to everybody once that name was registered unrestricted; test an ACE object of your own such as scriptname .. \".admin\"");
        }
        const lifecycle = /RegisterNetEvent\s*\(\s*["']([^"']+)["']/.exec(original);
        if (lifecycle && side === "server" && LIFECYCLE_EVENTS.test(lifecycle[1])) {
            add(rel, ln, "error", "net-event-lifecycle", `${lifecycle[1]} is raised by the server; RegisterNetEvent lets any client fire it, listen with AddEventHandler`);
        }
        if (side === "server" && /RegisterNetEvent\s*\(.*function\s*\(/.test(line)) {
            const body = code.slice(index + 1, index + 4).join("\n");
            if (!/local\s+\w+\s*=\s*source\b/.test(body)) {
                add(rel, ln, "warn", "capture-source", "capture local src = source on the first line of the handler");
            }
        }
        if (/RegisterNUICallback\s*\(/.test(line)) {
            lintNuiCallback(rel, code, index);
        }
        if (/(?<![=~<>])=\s*$/.test(line)) {
            let next = index + 1;
            while (next < code.length && !code[next].trim()) {
                next++;
            }
            const following = next < code.length ? code[next].trim() : "";
            if (!following || /^(?:(?:end|local|if|for|while|return|else|elseif|until|do|repeat|break|goto)(?![\w])|[})\]])/.test(following)) {
                add(rel, ln, "error", "syntax-assign", "assignment has no value after =");
            }
        }
    });

    if (!isManifest) {
        lintFlow(rel, code, side, scanBlocks(code));
        lintHandlers(rel, code, side, root);
        lintPlayerTables(rel, code, side, root);
    }

    if (isManifest) {
        lintManifest(rel, src, dirname(resolve(file)));
    }
}

function globRe(pattern) {
    const body = pattern.replace(/\\/g, "/").split("**").map((part) => part.split("*").map(escapeRe).join("[^/]*")).join(".*");
    return new RegExp(`^${body}$`);
}

function walkRelative(dir, base = dir, list = []) {
    for (const entry of readdirSync(dir)) {
        if (SKIP_DIRS.has(entry)) {
            continue;
        }
        const full = join(dir, entry);
        if (statSync(full).isDirectory()) {
            walkRelative(full, base, list);
        } else {
            list.push(relative(base, full).split(sep).join("/"));
        }
    }
    return list;
}

function lintSecretSurface(rel, src, dir) {
    const entries = [];
    for (const block of src.matchAll(/(?:shared_scripts?|client_scripts?|files?)\s*\(?\s*\{([\s\S]*?)\}/g)) {
        for (const item of block[1].matchAll(/["']([^"']+)["']/g)) {
            entries.push(item[1]);
        }
    }
    for (const item of src.matchAll(/(?:shared_script|client_script|file)\s*\(?\s*["']([^"']+)["']/g)) {
        entries.push(item[1]);
    }
    let listing = null;
    for (const entry of entries) {
        if (SECRET_PATH.test(entry)) {
            add(rel, 1, "error", "secret-surface", `${entry} is sent to every client; keep secret or server config files in server_scripts only`);
        } else if (entry.includes("*")) {
            listing = listing || walkRelative(dir);
            const pattern = globRe(entry);
            const hit = listing.find((path) => pattern.test(path) && SECRET_PATH.test(path));
            if (hit) {
                add(rel, 1, "error", "secret-surface", `${entry} matches ${hit}, which every client would download; split the server file out of the glob`);
            }
        }
    }
}

function lintManifest(rel, src, dir) {
    lintSecretSurface(rel, src, dir);
    if (/^\s*(dependencies|dependency)\b/m.test(src)) {
        add(rel, 1, "error", "no-dependencies", "remove dependencies from the manifest; set start order in server.cfg");
    }
    if (/^\s*escrow_ignore\b/m.test(src)) {
        add(rel, 1, "error", "no-escrow-ignore", "remove escrow_ignore from the manifest");
    }
    if (/config[\\/]function[\\/]|config\/function/.test(src)) {
        add(rel, 1, "error", "no-config-function", "remove config/function from the manifest");
    }
    for (const blockMatch of src.matchAll(/(?:client_scripts?|server_scripts?)\s*\(?\s*\{([\s\S]*?)\}/g)) {
        if (/["'][^"']*\bsh_[^"']*\.lua["']/.test(blockMatch[1])) {
            add(rel, 1, "error", "sh-in-wrong-block", "list core/sh_*.lua in shared_scripts, not client_scripts or server_scripts");
        }
    }
    if (/\buse_experimental_fxv2_oal\s*\(?/.test(src)) {
        add(rel, 1, "warn", "manifest-oal", "enable experimental OAL only after auditing native signatures and vector arguments");
    }
    if (/ui_page/.test(src) && !/files\s*\(?\s*\{/.test(src)) {
        add(rel, 1, "error", "manifest-files", "ui_page needs a files { } block listing UI assets");
    }
    if (/\bexports\s*\{/.test(src) || /server_exports\s*\{/.test(src)) {
        add(rel, 1, "warn", "manifest-exports", "declare exports with exports(\"name\", function) in code instead of the manifest");
    }
    for (const legacy of src.matchAll(/@(?:ox_lib|er_lib)\/init\.lua/g)) {
        const legacyLine = src.slice(0, legacy.index).split("\n").length;
        add(rel, legacyLine, "error", "legacy-lib", "use @1nfx_lib/init.lua instead of legacy ox_lib/er_lib");
    }
    const shared = /shared_scripts?\s*\(?\s*\{([\s\S]*?)\}/.exec(src);
    if (shared && /["']@1nfx_lib\/init\.lua["']/.test(shared[1]) && !/^\s*["']@1nfx_lib\/init\.lua["']/.test(shared[1])) {
        add(rel, 1, "warn", "manifest-order", "@1nfx_lib/init.lua should be the first shared script");
    }
}

function lintWeb(file, rel) {
    if (/\.min\.(js|css)$/.test(rel) || /vue\.global|react\.production/.test(rel) || /[\\/]assets[\\/][^\\/]+\.[a-z0-9_-]{6,}\.(js|css)$/i.test(rel)) {
        return;
    }
    const ext = extname(file).toLowerCase();
    const src = readFileSync(file, "utf8").replace(/\r\n/g, "\n");
    const kind = ext === ".css" ? "css" : [".html", ".vue", ".svelte"].includes(ext) ? "markup" : "js";
    for (const lineNo of scanWebComments(src, kind)) {
        add(rel, lineNo, "error", "no-comments", "comments are not allowed in produced UI code");
    }
    if (ext === ".css") {
        return;
    }
    const raw = src.split("\n");
    raw.forEach((line, index) => {
        const ln = index + 1;
        if (/\.innerHTML\s*[+]?=|insertAdjacentHTML|document\.write\s*\(|dangerouslySetInnerHTML|v-html=|\{@html/.test(line)) {
            add(rel, ln, "warn", "xss-sink", "render data with textContent / text bindings");
        }
        if (/\$\([^)]*\)\.html\s*\(/.test(line)) {
            add(rel, ln, "warn", "xss-sink", "render data with textContent / text bindings instead of jQuery html()");
        }
        if (/(fetch|\$\.post|axios\.post)\s*\(\s*["'`]https:\/\/[a-z0-9_-]+\//i.test(line)) {
            add(rel, ln, "warn", "hardcoded-nui-resource", "build NUI callback URLs with GetParentResourceName()");
        }
        if (/<script[^>]+src=["']https?:/i.test(line) || /<link[^>]+href=["']https?:/i.test(line)) {
            add(rel, ln, "warn", "remote-asset", "ship JS/CSS locally; no CDN at runtime");
        }
        if (/discord(app)?\.com\/api\/webhooks\//i.test(line)) {
            add(rel, ln, "error", "secret", "webhook URL in UI code");
        }
        if (kind === "js" && /^(const|let|var)\s+[A-Z][A-Z0-9_]*\s*=/.test(line)) {
            add(rel, ln, "warn", "no-file-constant", "no file-level constants; keep values as fields of the app object");
        }
    });
}

const targets = process.argv.slice(2);
if (targets.length === 0) {
    console.log("usage: node scripts/lint-resource.mjs <resource-folder> [more folders or files]");
    process.exit(2);
}

const jobs = [];
for (const target of targets) {
    for (const file of walk(target)) {
        jobs.push({ file, root: rootOf(file, target) });
    }
}
for (const { file, root } of jobs) {
    if (extname(file).toLowerCase() === ".lua") {
        indexLua(file, root);
    }
}
for (const { file, root } of jobs) {
    const rel = relative(process.cwd(), file) || file;
    const ext = extname(file).toLowerCase();
    if (ext === ".lua") {
        lintLua(file, rel, root);
    } else if ([".js", ".ts", ".tsx", ".jsx", ".html", ".vue", ".svelte", ".css"].includes(ext)) {
        lintWeb(file, rel);
    }
}

const order = { error: 0, warn: 1, info: 2 };
findings.sort((a, b) => a.file.localeCompare(b.file) || a.line - b.line || order[a.severity] - order[b.severity]);
for (const f of findings) {
    console.log(`${f.file.split(sep).join("/")}:${f.line} [${f.severity}] ${f.rule} - ${f.message}`);
}
const count = (s) => findings.filter((f) => f.severity === s).length;
console.log(`\n${count("error")} error(s), ${count("warn")} warning(s), ${count("info")} info`);
process.exit(count("error") > 0 ? 1 : 0);
