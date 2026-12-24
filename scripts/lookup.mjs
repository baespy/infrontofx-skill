#!/usr/bin/env node
import { existsSync, readdirSync, readFileSync, statSync } from "node:fs";
import { dirname, join, relative } from "node:path";
import { fileURLToPath } from "node:url";

class Lookup {
    constructor(argv) {
        this.root = join(dirname(fileURLToPath(import.meta.url)), "..");
        this.areas = {
            code: ["skills", "memory", "references", "rules", "checklists", "perf-forge/references", "originals/b3sty/skills", "originals/b3sty/memory", "originals/b3sty/modes"],
            map: ["map-forge/references", "map-forge/pipeline"],
            prop: ["prop-forge/references", "prop-forge/pipeline", "sculpt-forge/references"],
            car: ["car-forge/references"],
            ui: ["skills/ui", "ui-forge/references"],
            weapon: ["weapon-forge/references"],
            concept: ["concept-forge/references", "concept-forge/kit"],
        };
        this.area = this.option(argv, "--area") || "code";
        this.max = Number(this.option(argv, "-n")) || 3;
        this.limit = Number(this.option(argv, "--chars")) || 2200;
        const flags = new Set(["--area", "-n", "--chars"]);
        this.words = argv.filter((item, index) => !flags.has(item) && !flags.has(argv[index - 1])).join(" ").toLowerCase().split(/[^\p{L}\p{M}\p{N}_.]+/u).filter((word) => word.length > 1);
    }

    option(argv, name) {
        const index = argv.indexOf(name);
        return index >= 0 ? argv[index + 1] || "" : "";
    }

    files(path) {
        const full = join(this.root, path);
        if (!existsSync(full)) {
            return [];
        }
        if (statSync(full).isFile()) {
            return full.endsWith(".md") ? [full] : [];
        }
        return readdirSync(full).flatMap((name) => this.files(join(path, name)));
    }

    sections(file) {
        const name = relative(this.root, file).replace(/\\/g, "/");
        const parts = [];
        let current = { name, heading: "", line: 1, body: [] };
        let fenced = false;
        readFileSync(file, "utf8").split(/\r?\n/).forEach((text, index) => {
            fenced = /^\s*```/.test(text) ? !fenced : fenced;
            if (!fenced && /^#{1,4} /.test(text)) {
                parts.push(current);
                current = { name, heading: text.replace(/^#+ /, ""), line: index + 1, body: [] };
                return;
            }
            current.body.push(text);
        });
        return [...parts, current].filter((part) => part.body.join("").trim());
    }

    rank(all) {
        const texts = all.map((part) => part.body.join("\n").toLowerCase());
        const rarity = new Map(this.words.map((word) => [word, Math.log(1 + all.length / (1 + texts.filter((text) => text.includes(word)).length))]));
        return all.map((part, index) => {
            const heading = `${part.name} ${part.heading}`.toLowerCase();
            let hits = 0;
            let score = 0;
            for (const word of this.words) {
                const count = texts[index].split(word).length - 1;
                const titled = heading.includes(word);
                hits += count || titled ? 1 : 0;
                score += rarity.get(word) * (Math.min(count, 4) ** 0.5 + (titled ? 2 : 0));
            }
            const outside = part.name.startsWith("originals/");
            return { ...part, outside, score: score * (hits / this.words.length) ** 2 * (outside ? 0.9 : 1) / (1 + texts[index].length / 9000) };
        }).filter((part) => part.score > 0).sort((a, b) => b.score - a.score);
    }

    clip(part) {
        const lines = part.body.join("\n").trim().split("\n");
        const length = lines.join("\n").length;
        if (length <= this.limit) {
            return lines.join("\n");
        }
        const wanted = lines.map((line, index) => ({ line, index, hit: this.words.some((word) => line.toLowerCase().includes(word)) }));
        const kept = [];
        let used = 0;
        for (const item of [...wanted.filter((entry) => entry.hit), ...wanted.filter((entry) => !entry.hit)]) {
            if (used + item.line.length > this.limit) {
                continue;
            }
            used += item.line.length + 1;
            kept.push(item);
        }
        return `${kept.sort((a, b) => a.index - b.index).map((item) => item.line).join("\n")}\n[cut: ${length} characters in the full section]`;
    }

    run() {
        const folders = this.area === "all" ? Object.values(this.areas).flat() : this.areas[this.area];
        if (!this.words.length || !folders) {
            console.log(`node scripts/lookup.mjs <words> [--area ${Object.keys(this.areas).join("|")}|all] [-n 3] [--chars 2200]`);
            return 2;
        }
        const seen = new Set();
        const files = folders.flatMap((folder) => this.files(folder)).filter((file) => !seen.has(file) && seen.add(file));
        const found = this.rank(files.flatMap((file) => this.sections(file))).slice(0, this.max);
        if (!found.length) {
            console.log("nothing found; try other words or --area all");
            return 1;
        }
        for (const part of found) {
            console.log(`== ${part.name}:${part.line} ${part.heading}\n${this.clip(part)}\n`);
        }
        if (found.some((part) => part.outside)) {
            console.log("House rules win over text from originals/: events scriptname .. \":SV:x\", Core and 1nfx_lib, module methods, no comments, no dependencies in the manifest.");
        }
        return 0;
    }
}

process.exitCode = new Lookup(process.argv.slice(2)).run();
