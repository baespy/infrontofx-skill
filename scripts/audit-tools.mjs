#!/usr/bin/env node
import { createHash } from "node:crypto";
import { readFileSync, readdirSync, statSync, writeFileSync } from "node:fs";
import { extname, join, relative } from "node:path";

const SKIP_DIRS = new Set(["node_modules", ".git", "dist", "build", "vendor", "stream", "fonts"]);
const LUA_RULES = [
    ["net_event", "server", /RegisterNetEvent\s*\(\s*([^,]+?)\s*,/],
    ["net_event", "server", /RegisterServerEvent\s*\(\s*([^,]+?)\s*,/],
    ["callback", "server", /lib\.callback\.register\s*\(\s*([^,]+?)\s*,/],
    ["nui_callback", "client", /RegisterNUICallback\s*\(\s*([^,]+?)\s*,/],
    ["command", "server", /RegisterCommand\s*\(\s*([^,]+?)\s*,/],
    ["export", "either", /\bexports\s*\(\s*([^,]+?)\s*,/],
    ["http_handler", "server", /SetHttpHandler\s*\(()/],
    ["sql", "server", /(MySQL\.\w+(?:\.\w+)*)\s*\(/],
    ["state_bag", "either", /AddStateBagChangeHandler\s*\(\s*([^,]+?)\s*,/],
    ["builtin_event", "server", /AddEventHandler\s*\(\s*["'](weaponDamageEvent|explosionEvent|startProjectileEvent|ptFxEvent|removeAllWeaponsEvent|giveWeaponEvent|removeWeaponEvent|clearPedTasksEvent|respawnPlayerPedEvent|fireEvent)["']/],
];
const WEB_RULES = [
    /\.innerHTML\s*[+]?=/,
    /\.outerHTML\s*=/,
    /insertAdjacentHTML\s*\(/,
    /dangerouslySetInnerHTML/,
    /v-html/,
    /\{@html/,
    /document\.write\s*\(/,
];
const VERDICTS = ["confirmed", "needs_validation", "rejected"];
const SURFACES = ["net_event", "builtin_event", "nui_callback", "command", "callback", "export", "http_handler", "sql", "xss", "state_bag", "other"];
const SEVERITIES = ["critical", "high", "medium", "low", "informational"];
const CONFIDENCE = ["high", "medium", "low"];
const TRACE_KINDS = ["entrypoint", "propagation", "sink"];
const COMMON = ["fingerprint", "verdict", "surface", "title", "description", "trace", "evidence"];
const ALLOWED = {
    confirmed: [...COMMON, "root_cause", "intended_behavior", "conditions", "abuse", "remediation", "severity", "confidence"],
    needs_validation: [...COMMON, "claimed_root_cause", "blockers", "validation_plan"],
    rejected: [...COMMON, "claimed_root_cause", "reason"],
};
const REQUIRED = {
    confirmed: ["root_cause", "intended_behavior", "conditions", "abuse", "remediation", "severity", "confidence"],
    needs_validation: ["claimed_root_cause", "blockers", "validation_plan"],
    rejected: ["claimed_root_cause", "reason"],
};

function walk(target, files = []) {
    if (statSync(target).isFile()) {
        files.push(target);
        return files;
    }
    for (const entry of readdirSync(target)) {
        if (!SKIP_DIRS.has(entry)) {
            walk(join(target, entry), files);
        }
    }
    return files;
}

function buildLedger(root) {
    const units = [];
    for (const file of walk(root)) {
        const ext = extname(file).toLowerCase();
        const rel = relative(root, file).split("\\").join("/") || file;
        const lines = readFileSync(file, "utf8").replace(/\r\n/g, "\n").split("\n");
        lines.forEach((raw, index) => {
            const line = ext === ".lua" ? raw.replace(/--.*$/, "") : raw.replace(/\/\/.*$/, "");
            const place = /(^|\/)(cl_|client)/.test(rel) ? "client" : /(^|\/)(sv_|server)/.test(rel) ? "server" : null;
            const rules = ext === ".lua" ? LUA_RULES : [".js", ".jsx", ".ts", ".tsx", ".vue", ".svelte", ".html"].includes(ext) ? WEB_RULES.map((rule) => ["xss", "client", rule]) : [];
            for (const [surface, side, pattern] of rules) {
                const match = pattern.exec(line);
                if (match) {
                    const name = (match[1] || "").trim();
                    const id = createHash("sha1").update(`${surface}\0${rel}\0${name}\0${index + 1}`).digest("hex").slice(0, 10);
                    units.push({ unit_id: `${surface}-${id}`, surface, side: surface === "nui_callback" || surface === "xss" ? "client" : place || side, name, file: rel, line: index + 1, snippet: raw.trim().slice(0, 160), status: "planned" });
                }
            }
        });
    }
    return units;
}

function validateRecord(record, index, errors) {
    const tag = `[${record && record.fingerprint ? record.fingerprint : `#${index}`}]`;
    const fail = (message) => errors.push(`${tag} ${message}`);
    if (!record || typeof record !== "object" || Array.isArray(record)) {
        fail("record must be an object");
        return;
    }
    if (typeof record.fingerprint !== "string" || !/^[A-Za-z0-9][A-Za-z0-9._:/@+-]*$/.test(record.fingerprint)) {
        fail("fingerprint must be a stable id matching ^[A-Za-z0-9][A-Za-z0-9._:/@+-]*$");
    }
    if (!VERDICTS.includes(record.verdict)) {
        fail(`verdict must be one of ${VERDICTS.join(", ")}`);
        return;
    }
    for (const key of Object.keys(record)) {
        if (!ALLOWED[record.verdict].includes(key)) {
            fail(`field ${key} is not allowed on a ${record.verdict} record`);
        }
    }
    for (const key of [...COMMON, ...REQUIRED[record.verdict]]) {
        if (!(key in record) || record[key] === "" || (Array.isArray(record[key]) && record[key].length === 0)) {
            fail(`missing or empty field ${key}`);
        }
    }
    if (!SURFACES.includes(record.surface)) {
        fail(`surface must be one of ${SURFACES.join(", ")}`);
    }
    if (record.verdict === "confirmed") {
        if (!SEVERITIES.includes(record.severity)) {
            fail(`severity must be one of ${SEVERITIES.join(", ")}`);
        }
        if (!CONFIDENCE.includes(record.confidence)) {
            fail(`confidence must be one of ${CONFIDENCE.join(", ")}`);
        }
    }
    if (record.verdict === "needs_validation") {
        const plan = record.validation_plan;
        if (!plan || typeof plan !== "object" || !(plan.local || plan.live_test_server)) {
            fail("validation_plan needs a local or live_test_server step");
        }
    }
    const trace = Array.isArray(record.trace) ? record.trace : [];
    trace.forEach((step, k) => {
        if (!step || !TRACE_KINDS.includes(step.kind) || typeof step.file !== "string" || !step.file || /^([A-Za-z]:|[\\/])/.test(step.file) || step.file.includes("..") || !Number.isInteger(step.line) || step.line < 1) {
            fail(`trace step ${k + 1} needs kind, a repo-relative file and a positive line`);
        }
    });
    if (trace.length > 1 && (trace[0].kind !== "entrypoint" || trace[trace.length - 1].kind !== "sink")) {
        fail("a multi-step trace starts with entrypoint and ends with sink");
    }
}

function validateFindings(path) {
    const errors = [];
    let list;
    try {
        list = JSON.parse(readFileSync(path, "utf8"));
    } catch (error) {
        return [`invalid JSON: ${error.message}`];
    }
    if (!Array.isArray(list)) {
        return ["top level must be an array of records"];
    }
    const seen = new Set();
    list.forEach((record, index) => {
        validateRecord(record, index, errors);
        if (record && seen.has(record.fingerprint)) {
            errors.push(`[${record.fingerprint}] duplicate fingerprint`);
        }
        seen.add(record && record.fingerprint);
    });
    return errors;
}

function scoreFindings(findingsPath, expectationsPath, name) {
    const findings = JSON.parse(readFileSync(findingsPath, "utf8")).filter((item) => item.verdict !== "rejected");
    const key = JSON.parse(readFileSync(expectationsPath, "utf8"));
    const planted = key.cases[name] || [];
    const decoys = (key.decoys && key.decoys[name]) || [];
    const used = new Set();
    const strength = (item, expectation) => {
        const text = `${item.title} ${item.description} ${item.surface}`.toLowerCase();
        return (item.trace || []).some((step) => step.file.endsWith(expectation.file)) ? expectation.keywords.filter((word) => text.includes(word.toLowerCase())).length : 0;
    };
    const hits = (item, expectation) => strength(item, expectation) > 0;
    const pairs = [];
    planted.forEach((expectation, e) => findings.forEach((item, k) => pairs.push({ e, k, score: strength(item, expectation) })));
    const assigned = new Map();
    for (const pair of pairs.filter((item) => item.score > 0).sort((a, b) => b.score - a.score || a.e - b.e || a.k - b.k)) {
        if (!assigned.has(pair.e) && !used.has(pair.k)) {
            assigned.set(pair.e, pair.k);
            used.add(pair.k);
        }
    }
    const rows = planted.map((expectation, e) => {
        const at = assigned.has(e) ? assigned.get(e) : -1;
        const item = at >= 0 ? findings[at] : null;
        const low = item && item.verdict === "confirmed" && SEVERITIES.indexOf(item.severity) > SEVERITIES.indexOf(expectation.min_severity);
        return { id: expectation.id, found: Boolean(item), confirmed: Boolean(item && item.verdict === "confirmed"), low: Boolean(low) };
    });
    const decoyHits = findings.filter((item) => decoys.some((decoy) => hits(item, decoy)));
    const extras = findings.filter((item, k) => !used.has(k) && !decoyHits.includes(item));
    const found = rows.filter((row) => row.found).length;
    console.log(`recall ${found}/${planted.length} (confirmed ${rows.filter((row) => row.confirmed).length})`);
    for (const row of rows.filter((item) => !item.found)) {
        console.log(`missed ${row.id}`);
    }
    for (const row of rows.filter((item) => item.low)) {
        console.log(`severity below the minimum: ${row.id}`);
    }
    console.log(`decoy hits ${decoyHits.length}`);
    for (const item of decoyHits) {
        console.log(`false positive: ${item.fingerprint}`);
    }
    console.log(`extras ${extras.length}`);
    return found === planted.length && decoyHits.length === 0 ? 0 : 1;
}

const [command, first, second, third] = process.argv.slice(2);
if (command === "ledger" && first) {
    const units = buildLedger(first);
    const out = second === "--out" ? third : null;
    if (out) {
        writeFileSync(out, JSON.stringify(units, null, 2) + "\n");
    }
    for (const unit of units) {
        console.log(`${unit.surface.padEnd(13)} ${unit.side.padEnd(7)} ${unit.file}:${unit.line}  ${unit.name}`);
    }
    const counts = {};
    for (const unit of units) {
        counts[unit.surface] = (counts[unit.surface] || 0) + 1;
    }
    console.log(`\n${units.length} unit(s): ${Object.entries(counts).map(([surface, count]) => `${surface} ${count}`).join(", ") || "none"}`);
    process.exit(0);
}
if (command === "validate" && first) {
    const errors = validateFindings(first);
    for (const error of errors) {
        console.log(error);
    }
    console.log(errors.length === 0 ? "findings valid" : `${errors.length} error(s)`);
    process.exit(errors.length === 0 ? 0 : 1);
}
if (command === "score" && first && second && third) {
    process.exit(scoreFindings(first, second, third));
}
console.log("usage: node scripts/audit-tools.mjs ledger <resource> [--out ledger.json]\n       node scripts/audit-tools.mjs validate <findings.json>\n       node scripts/audit-tools.mjs score <findings.json> <expectations.json> <case>");
process.exit(2);
