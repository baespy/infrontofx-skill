#!/usr/bin/env node
import { mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { gunzipSync } from "node:zlib";

class GetFont {
    constructor(argv) {
        this.args = argv;
        this.name = (argv[0] || "").toLowerCase().replace(/\s+/g, "-");
        this.weights = this.option("--weights", "400,600").split(",").map((weight) => weight.trim());
        this.subsets = this.option("--subsets", "thai,latin").split(",").map((subset) => subset.trim());
        this.out = this.option("--out", "fonts");
    }

    option(flag, fallback) {
        const index = this.args.indexOf(flag);
        return index >= 0 && this.args[index + 1] ? this.args[index + 1] : fallback;
    }

    async fetch(url) {
        const reply = await fetch(url);
        if (!reply.ok) {
            throw new Error(`${reply.status} for ${url}`);
        }
        return reply;
    }

    unpack(archive) {
        const files = new Map();
        for (let at = 0; at + 512 <= archive.length;) {
            const name = archive.toString("utf8", at, at + 100).replace(/\0.*$/s, "");
            if (!name) {
                break;
            }
            const size = parseInt(archive.toString("ascii", at + 124, at + 136).replace(/\0.*$/s, "").trim(), 8) || 0;
            files.set(name.replace(/^package\//, ""), archive.subarray(at + 512, at + 512 + size));
            at += 512 + Math.ceil(size / 512) * 512;
        }
        return files;
    }

    async run() {
        if (!/^[a-z0-9-]+$/.test(this.name)) {
            console.log("usage: node get-font.mjs <name> [--weights 400,600] [--subsets thai,latin] [--out <folder>]");
            process.exitCode = 2;
            return;
        }
        const info = await (await this.fetch(`https://registry.npmjs.org/@fontsource/${this.name}/latest`)).json();
        const files = this.unpack(gunzipSync(Buffer.from(await (await this.fetch(info.dist.tarball)).arrayBuffer())));
        const meta = JSON.parse(files.get("metadata.json") || "{}");
        const ranges = JSON.parse(files.get("unicode.json") || "{}");
        const family = meta.family || this.name;
        const rules = [];
        let bytes = 0;
        mkdirSync(this.out, { recursive: true });
        for (const weight of this.weights) {
            for (const subset of this.subsets) {
                const file = `${this.name}-${subset}-${weight}-normal.woff2`;
                const data = files.get(`files/${file}`);
                if (!data) {
                    console.log(`[skip] ${family} has no ${subset} ${weight}`);
                    continue;
                }
                writeFileSync(join(this.out, file), data);
                bytes += data.length;
                const range = ranges[subset] ? `\n    unicode-range: ${ranges[subset]};` : "";
                rules.push(`@font-face {\n    font-family: "${family}";\n    font-weight: ${weight};\n    font-display: block;\n    src: url("${file}") format("woff2");${range}\n}\n`);
            }
        }
        if (rules.length === 0) {
            console.log(`FONT_FAIL nothing matched; weights: ${(meta.weights || []).join(", ")}; subsets: ${(meta.subsets || []).join(", ")}`);
            process.exitCode = 1;
            return;
        }
        writeFileSync(join(this.out, `${this.name}.css`), rules.join("\n"));
        writeFileSync(join(this.out, `${this.name}-LICENSE.txt`), files.get("LICENSE") || "");
        console.log(`FONT_DONE "${family}" files=${rules.length} kb=${Math.round(bytes / 1024)} licence=${info.license} css=${join(this.out, `${this.name}.css`)}`);
    }
}

await new GetFont(process.argv.slice(2)).run().catch((error) => {
    console.log(`FONT_FAIL ${error.message}`);
    process.exitCode = 1;
});
