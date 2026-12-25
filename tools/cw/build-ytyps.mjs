#!/usr/bin/env node
import { spawnSync } from "node:child_process";
import { copyFileSync, existsSync, mkdirSync, mkdtempSync, readFileSync, readdirSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { basename, dirname, join, resolve } from "node:path";

class YtypRegistry {
    constructor(argv) {
        const places = argv.filter((item, index) => !item.startsWith("--") && !["--out", "--skip"].includes(argv[index - 1]));
        this.root = places[0] ? resolve(places[0]) : "";
        this.out = this.option(argv, "--out");
        this.skip = new Set(["bob74_ipl", ...this.option(argv, "--skip").split(",").filter(Boolean)]);
        this.dry = argv.includes("--dry-run");
        this.tool = join(process.env.INF_CW_DIR || "", "MergeYtyp.exe");
    }

    option(argv, name) {
        const index = argv.indexOf(name);
        return index >= 0 ? argv[index + 1] || "" : "";
    }

    entries(folder) {
        try {
            return readdirSync(folder, { withFileTypes: true });
        } catch {
            return [];
        }
    }

    manifest(folder) {
        return ["fxmanifest.lua", "__resource.lua"].map((name) => join(folder, name)).find((path) => existsSync(path)) || "";
    }

    resources(folder) {
        if (this.manifest(folder)) {
            return [folder];
        }
        return this.entries(folder).filter((entry) => entry.isDirectory()).flatMap((entry) => this.resources(join(folder, entry.name)));
    }

    ytyps(folder) {
        return this.entries(folder).flatMap((entry) => {
            const path = join(folder, entry.name);
            return entry.isDirectory() ? this.ytyps(path) : entry.name.toLowerCase().endsWith(".ytyp") ? [path] : [];
        });
    }

    collect() {
        const packs = [];
        for (const folder of this.resources(this.root)) {
            const name = basename(folder);
            const text = readFileSync(this.manifest(folder), "utf8");
            if (this.skip.has(name) || (this.out && resolve(this.out).startsWith(resolve(folder)))) {
                console.log(`skipped  ${name}`);
                continue;
            }
            const source = this.ytyps(join(folder, "_ytyp_source"));
            const live = /this_is_a_map|DLC_ITYP_REQUEST/i.test(text) ? this.ytyps(join(folder, "stream")) : [];
            if (source.length + live.length) {
                console.log(`${String(source.length + live.length).padStart(4)} ytyp  ${name}${live.length ? "  (still streams its own: remove them there after the merge)" : ""}`);
                packs.push({ name, files: [...source, ...live] });
            }
        }
        return packs;
    }

    run() {
        if (!this.root || (!this.out && !this.dry)) {
            console.log("node scripts/pipeline.mjs tools cw/build-ytyps <resources folder> --out <resource>/stream/server_ityp_all.ytyp [--skip a,b]\nadd --dry-run to see what would be merged");
            return 2;
        }
        const packs = this.collect();
        const count = packs.reduce((sum, pack) => sum + pack.files.length, 0);
        console.log(`${count} ytyp files in ${packs.length} resources`);
        if (this.dry || count === 0) {
            return count ? 0 : 1;
        }
        if (!existsSync(this.tool)) {
            console.error("MergeYtyp.exe not found: node scripts/pipeline.mjs setup (Windows)");
            return 2;
        }
        const stage = mkdtempSync(join(tmpdir(), "ytyp-"));
        try {
            for (const pack of packs) {
                pack.files.forEach((file, index) => {
                    const folder = join(stage, pack.name.replace(/[^\w.-]/g, "_"), String(index));
                    mkdirSync(folder, { recursive: true });
                    copyFileSync(file, join(folder, basename(file)));
                });
            }
            mkdirSync(dirname(resolve(this.out)), { recursive: true });
            const result = spawnSync(this.tool, [stage, resolve(this.out), basename(this.out, ".ytyp")], { stdio: "inherit", windowsHide: true });
            return result.status === 0 ? 0 : 1;
        } finally {
            rmSync(stage, { recursive: true, force: true });
        }
    }
}

process.exitCode = new YtypRegistry(process.argv.slice(2)).run();
