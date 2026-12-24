#!/usr/bin/env node
import { spawnSync } from "node:child_process";
import { existsSync, mkdirSync, readdirSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { basename, dirname, join, resolve } from "node:path";

class Natives {
    constructor(argv) {
        this.update = argv.includes("--update");
        this.words = argv.filter((item) => !item.startsWith("--"));
        this.cache = join(resolve(process.env.INFRONTOFX_CACHE || join(tmpdir(), "infrontofx")), "natives");
        this.sources = [
            { name: "game", url: "https://github.com/citizenfx/natives", folder: "" },
            { name: "cfx", url: "https://github.com/citizenfx/fivem", folder: "ext/native-decls" },
        ];
    }

    git(args) {
        const result = spawnSync("git", args, { encoding: "utf8", windowsHide: true });
        if (result.status !== 0) {
            throw new Error(result.error ? "git is not on PATH" : result.stderr.trim());
        }
    }

    fetch(source) {
        const target = join(this.cache, source.name);
        const done = join(target, ".git", "infrontofx-ready");
        if (existsSync(done) && !this.update) {
            return target;
        }
        rmSync(target, { recursive: true, force: true });
        mkdirSync(this.cache, { recursive: true });
        const partial = source.folder ? ["--filter=blob:none", "--sparse"] : [];
        this.git(["clone", "-q", "--depth", "1", ...partial, source.url, target]);
        if (source.folder) {
            this.git(["-C", target, "sparse-checkout", "set", source.folder]);
        }
        mkdirSync(done);
        return target;
    }

    files(path) {
        return readdirSync(path, { withFileTypes: true }).filter((entry) => entry.name !== ".git").flatMap((entry) => {
            const full = join(path, entry.name);
            return entry.isDirectory() ? this.files(full) : entry.name.endsWith(".md") && entry.name !== "README.md" ? [full] : [];
        });
    }

    plain(text) {
        return text.toLowerCase().replace(/[^a-z0-9]/g, "");
    }

    show(path) {
        const text = readFileSync(path, "utf8").replace(/\r\n/g, "\n");
        const side = /^apiset:\s*(\w+)/m.exec(text);
        const group = /^ns:\s*(\w+)/m.exec(text);
        const isGame = path.startsWith(join(this.cache, "game"));
        const body = text.replace(/^---[\s\S]*?---\n/, "").replace(/```(js|cs|csharp|ts|javascript|typescript)\n[\s\S]*?```\n?/g, "").replace(/\n{3,}/g, "\n\n").trim();
        const where = side ? side[1] : isGame ? "client (a few also exist on the server)" : "client";
        console.log(`== ${basename(path, ".md")}  [${group ? group[1] : basename(dirname(path))}]  runs on: ${where}\n${body.slice(0, 3500)}\n`);
    }

    run() {
        if (!this.words.length) {
            console.log("node scripts/natives.mjs <Name, 0xHASH or words> [--update]");
            return 2;
        }
        const files = this.sources.flatMap((source) => this.files(join(this.fetch(source), source.folder)));
        const query = this.plain(this.words.join(""));
        if (/^0x[0-9a-f]{8,16}$/i.test(this.words[0])) {
            const hit = files.find((path) => readFileSync(path, "utf8").toLowerCase().includes(this.words[0].toLowerCase()));
            if (hit) {
                this.show(hit);
                return 0;
            }
        }
        const exact = files.filter((path) => this.plain(basename(path, ".md")) === query);
        if (exact.length) {
            exact.forEach((path) => this.show(path));
            return 0;
        }
        const parts = this.words.map((word) => this.plain(word)).filter(Boolean);
        const near = files.filter((path) => parts.every((part) => this.plain(basename(path, ".md")).includes(part)));
        const found = near.length ? near : files.filter((path) => {
            const text = readFileSync(path, "utf8").toLowerCase();
            return this.words.every((word) => text.includes(word.toLowerCase()));
        });
        if (!found.length) {
            console.log(`no native matches "${this.words.join(" ")}"; do not use it from memory`);
            return 1;
        }
        console.log(`no native with exactly that name; ${found.length} close:`);
        console.log(found.slice(0, 40).map((path) => basename(path, ".md")).sort().join("\n"));
        return found.length === 1 ? (this.show(found[0]), 0) : 1;
    }
}

try {
    process.exitCode = new Natives(process.argv.slice(2)).run();
} catch (error) {
    console.error(error.message);
    process.exitCode = 3;
}
