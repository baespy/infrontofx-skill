#!/usr/bin/env node
import { readFileSync, existsSync, mkdtempSync, readdirSync, rmSync, statSync, writeFileSync } from "node:fs";
import { join, dirname } from "node:path";
import { tmpdir } from "node:os";
import { spawn, spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";

const ROOT = join(dirname(fileURLToPath(import.meta.url)), "..");
const failures = [];
let passed = 0;

function findBash() {
    if (process.env.BASH_PATH) {
        return process.env.BASH_PATH;
    }
    if (process.platform !== "win32") {
        return "bash";
    }
    const candidates = [
        join(process.env.ProgramFiles || "C:\\Program Files", "Git", "bin", "bash.exe"),
        join(process.env.LOCALAPPDATA || "", "Programs", "Git", "bin", "bash.exe"),
    ];
    const git = spawnSync("where", ["git"], { encoding: "utf8" });
    if (git.status === 0) {
        const first = git.stdout.split(/\r?\n/)[0].trim();
        candidates.push(join(dirname(dirname(first)), "bin", "bash.exe"));
    }
    const found = candidates.find((path) => path && existsSync(path));
    if (!found) {
        console.log("bash not found; set BASH_PATH to Git Bash");
        process.exit(2);
    }
    return found;
}

function check(name, ok, detail) {
    if (ok) {
        passed++;
    } else {
        failures.push(`${name}: ${detail}`);
    }
}

function skillsFrom(text) {
    const match = /load (.*) before acting/.exec(text);
    if (!match) {
        return [];
    }
    return match[1].split(", ").map((item) => item.replace(/ \(.*\)$/, "")).sort();
}

function runRouter(bash, payload, tmp) {
    const result = spawnSync(bash, [join(ROOT, "hooks", "skill-router.sh")], {
        input: JSON.stringify(payload),
        encoding: "utf8",
        env: { ...process.env, TMPDIR: tmp },
    });
    return result.stdout;
}

function testHooks() {
    const bash = findBash();
    const tmp = mkdtempSync(join(tmpdir(), "infrontofx-hook-"));
    const rows = readFileSync(join(ROOT, "tests", "hooks", "cases.tsv"), "utf8").replace(/\r\n/g, "\n").split("\n").filter((row) => row.length > 0);
    rows.forEach((row, index) => {
        const [prompt, expected = ""] = row.split("\t");
        const want = expected.split(",").map((item) => item.trim()).filter(Boolean).sort();
        const id = `case-${index}`;
        const claude = runRouter(bash, { session_id: id, hook_event_name: "UserPromptSubmit", prompt }, tmp);
        const got = skillsFrom(claude);
        check(`hook claude "${prompt}"`, JSON.stringify(got) === JSON.stringify(want), `want [${want}] got [${got}]`);
        if (want.length > 0) {
            let shape = false;
            try {
                shape = JSON.parse(claude).hookSpecificOutput.hookEventName === "UserPromptSubmit";
            } catch {
                shape = false;
            }
            check(`hook claude json "${prompt}"`, shape, `bad JSON: ${claude}`);
        } else {
            check(`hook claude silent "${prompt}"`, claude === "", `expected no output, got ${claude}`);
        }
        const again = runRouter(bash, { session_id: id, hook_event_name: "UserPromptSubmit", prompt }, tmp);
        check(`hook claude repeat "${prompt}"`, again === "", `repeat should print nothing, got ${again}`);
    });
    rmSync(tmp, { recursive: true, force: true });
}

function testLint() {
    const dir = join(ROOT, "tests", "lint");
    const cases = JSON.parse(readFileSync(join(dir, "cases.json"), "utf8"));
    for (const item of cases) {
        const result = spawnSync(process.execPath, [join(ROOT, "scripts", "lint-resource.mjs"), join(dir, item.file)], { encoding: "utf8" });
        const rules = new Set([...result.stdout.matchAll(/\[(?:error|warn|info)\] ([\w-]+)/g)].map((match) => match[1]));
        for (const rule of item.expect || []) {
            check(`lint ${item.file} finds ${rule}`, rules.has(rule), `missing ${rule}; output:\n${result.stdout}`);
        }
        for (const rule of item.forbid || []) {
            check(`lint ${item.file} skips ${rule}`, !rules.has(rule), `unexpected ${rule}; output:\n${result.stdout}`);
        }
    }
    const template = spawnSync(process.execPath, [join(ROOT, "scripts", "lint-resource.mjs"), join(ROOT, "templates", "resource")], { encoding: "utf8" });
    check("lint template has no errors", template.status === 0, template.stdout);
}

function testAudit() {
    const dir = join(ROOT, "tests", "audit");
    const tool = join(ROOT, "scripts", "audit-tools.mjs");
    const keyPath = join(dir, "EXPECTATIONS.json");
    const caseDir = join(dir, "cases", "shop_planted");
    const run = (args) => spawnSync(process.execPath, args, { encoding: "utf8" });
    const good = run([tool, "validate", join(dir, "findings_good.json")]);
    check("audit validate accepts good findings", good.status === 0, good.stdout);
    for (const [file, expected] of [["findings_bad_severity.json", "severity is not allowed"], ["findings_bad_trace.json", "multi-step trace"]]) {
        const bad = run([tool, "validate", join(dir, file)]);
        check(`audit validate rejects ${file}`, bad.status === 1 && bad.stdout.includes(expected), bad.stdout);
    }
    const score = run([tool, "score", join(dir, "findings_good.json"), keyPath, "shop_planted"]);
    check("audit score counts recall and no decoy hit", score.stdout.includes("recall 2/10") && score.stdout.includes("decoy hits 0"), score.stdout);
    const decoy = run([tool, "score", join(dir, "findings_decoy.json"), keyPath, "shop_planted"]);
    check("audit score reports a decoy hit", decoy.stdout.includes("decoy hits 1"), decoy.stdout);
    const ledger = run([tool, "ledger", caseDir]);
    for (const surface of ["net_event", "nui_callback", "command", "sql", "xss"]) {
        check(`audit ledger lists ${surface}`, new RegExp(`^${surface}\\s`, "m").test(ledger.stdout), ledger.stdout);
    }
    const lint = run([join(ROOT, "scripts", "lint-resource.mjs"), caseDir]);
    const found = [...lint.stdout.matchAll(/^(\S+):\d+ \[\w+\] ([\w-]+)/gm)].map((match) => ({ file: match[1], rule: match[2] }));
    const key = JSON.parse(readFileSync(keyPath, "utf8"));
    for (const item of key.cases.shop_planted.filter((entry) => entry.lint_rule)) {
        check(`lint catches planted ${item.id}`, found.some((hit) => hit.file.endsWith(item.file) && hit.rule === item.lint_rule), lint.stdout);
    }
    const newRules = new Set(key.cases.shop_planted.map((entry) => entry.lint_rule).concat(["unvalidated-payload", "players-poll", "loop-no-yield", "asset-wait-unbounded", "not-precedence"]));
    for (const decoyItem of key.decoys.shop_planted) {
        const wrong = found.filter((hit) => hit.file.endsWith(decoyItem.file) && newRules.has(hit.rule));
        check(`lint leaves decoy ${decoyItem.id} alone`, wrong.length === 0, JSON.stringify(wrong));
    }
}

function runLater(tool, args) {
    return new Promise((done) => {
        const child = spawn(process.execPath, [join(ROOT, "ui-forge", "scripts", tool), ...args]);
        let stdout = "";
        child.stdout.on("data", (chunk) => {
            stdout += chunk;
        });
        child.on("close", (status) => done({ status, stdout }));
    });
}

async function testUi() {
    const dir = join(ROOT, "tests", "ui");
    const want = JSON.parse(readFileSync(join(dir, "cases.json"), "utf8"));
    const run = (tool, args) => spawnSync(process.execPath, [join(ROOT, "ui-forge", "scripts", tool), ...args], { encoding: "utf8" });
    const page = join(ROOT, "templates", "resource", "html");
    const scanned = run("ui-scan.mjs", [join(dir, "bad")]);
    for (const rule of want.scan) {
        check(`ui-scan finds ${rule}`, scanned.stdout.includes(`] ${rule} `), scanned.stdout);
    }
    const clean = run("ui-scan.mjs", [page, "--strict"]);
    check("ui-scan passes the template", clean.status === 0, clean.stdout);
    for (const [query, expected] of want.search) {
        const [words, domain] = query.split(" --domain ");
        const found = run("ui-search.mjs", domain ? [words, "--domain", domain] : [words]);
        check(`ui-search "${query}"`, found.stdout.includes(expected), found.stdout.slice(0, 400));
    }
    const out = mkdtempSync(join(tmpdir(), "infrontofx-ui-"));
    const [planted, good] = await Promise.all([
        runLater("ui-shot.mjs", [join(dir, "bad"), "--scenario", join(dir, "bad.scenario.json"), "--out", join(out, "bad")]),
        runLater("ui-shot.mjs", [page, "--scenario", join(ROOT, "ui-forge", "templates", "scenario.example.json"), "--out", join(out, "good")]),
    ]);
    if (planted.status === 3 && planted.stdout.includes("Chrome or Edge not found")) {
        console.log("ui-shot tests skipped: Chrome or Edge not found");
    } else {
        for (const rule of want.shot) {
            check(`ui-shot finds ${rule}`, planted.stdout.includes(`] ${rule} `), planted.stdout);
        }
        check("ui-shot passes the template", good.status === 0 && existsSync(join(out, "good", "sheet.png")), good.stdout);
    }
    rmSync(out, { recursive: true, force: true });
}

function testTools() {
    const run = (script, args) => spawnSync(process.execPath, [join(ROOT, script), ...args], { encoding: "utf8" });
    const cases = [
        [["CreateVehicle", "server", "returns", "0"], "skills/common/server-facts.md"],
        [["latent", "event", "source", "0"], "Latent"],
        [["steering", "lock", "donor", "--area", "car"], "car-forge/references/technique.md"],
        [["visible", "ground", "--area", "map"], "map-forge/pipeline/"],
    ];
    for (const [args, expected] of cases) {
        const found = run("scripts/lookup.mjs", args);
        check(`lookup "${args.join(" ")}"`, found.status === 0 && found.stdout.includes(expected), found.stdout.slice(0, 400));
    }
    const doctor = run("scripts/pipeline.mjs", ["doctor"]);
    check("pipeline doctor lists every tool", doctor.status === 0 && doctor.stdout.includes("build a car") && doctor.stdout.includes("Sollumz"), doctor.stdout + doctor.stderr);
    for (const [suite, script] of [["prop", "build_prop.py"], ["map", "map_build.py"], ["car", "car_build.py"], ["livery", "uvraster.py"], ["anim", "anim_build.py"]]) {
        const listed = run("scripts/pipeline.mjs", [suite]);
        check(`pipeline lists ${suite}`, listed.stdout.includes(script), listed.stdout + listed.stderr);
    }
    const launchers = ["infrontofx-blender", "infrontofx-nui"].map((name) => readFileSync(join(ROOT, "plugins", name, "launch.mjs"), "utf8"));
    check("both MCP plugins ship the same launcher", launchers[0] === launchers[1]);
    const dir = mkdtempSync(join(tmpdir(), "infrontofx-board-"));
    writeFileSync(join(dir, "spec.json"), readFileSync(join(ROOT, "concept-forge", "kit", "example-prop.json")));
    const prompts = run("concept-forge/kit/prompts.mjs", [join(dir, "spec.json")]);
    check("board kit writes prompts", prompts.status === 0 && existsSync(join(dir, "prompts", "1a.txt")), prompts.stdout + prompts.stderr);
    rmSync(dir, { recursive: true, force: true });
}

function docFiles(dir, list = []) {
    for (const entry of readdirSync(dir)) {
        const full = join(dir, entry);
        if (statSync(full).isDirectory()) {
            docFiles(full, list);
        } else if (entry.endsWith(".md")) {
            list.push(full);
        }
    }
    return list;
}

function testDocExamples() {
    const tmp = mkdtempSync(join(tmpdir(), "infrontofx-doc-"));
    const origins = [];
    for (const folder of ["skills", "memory", "checklists", "rules", "references"]) {
        for (const file of docFiles(join(ROOT, folder))) {
            const lines = readFileSync(file, "utf8").replace(/\r\n/g, "\n").split("\n");
            for (let i = 0; i < lines.length; i++) {
                if (/^\s*```lua\s*$/.test(lines[i])) {
                    const body = [];
                    let j = i + 1;
                    while (j < lines.length && lines[j].trim() !== "```") {
                        body.push(lines[j++]);
                    }
                    writeFileSync(join(tmp, `sv_block_${origins.length}.lua`), body.join("\n") + "\n");
                    origins.push(`${file.slice(ROOT.length + 1).split("\\").join("/")}:${i + 1}`);
                    i = j;
                }
            }
        }
    }
    const lint = spawnSync(process.execPath, [join(ROOT, "scripts", "lint-resource.mjs"), tmp], { encoding: "utf8" });
    const structural = new Set(["no-comments", "unbalanced-blocks", "unbalanced-brackets", "syntax-assign"]);
    const wrong = [...lint.stdout.matchAll(/sv_block_(\d+)\.lua:\d+ \[error\] ([\w-]+)/g)].filter((match) => structural.has(match[2])).map((match) => `${origins[Number(match[1])]} ${match[2]}`);
    check(`doc lua examples (${origins.length}) have no comments and balanced blocks`, wrong.length === 0, wrong.join("\n"));
    rmSync(tmp, { recursive: true, force: true });
}

testTools();
const ui = testUi();
testHooks();
testLint();
testAudit();
await ui;
testDocExamples();
for (const failure of failures) {
    console.log(`FAIL ${failure}`);
}
console.log(`\n${passed} passed, ${failures.length} failed`);
process.exit(failures.length > 0 ? 1 : 0);
