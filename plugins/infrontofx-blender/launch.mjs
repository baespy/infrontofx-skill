#!/usr/bin/env node
import { spawn, spawnSync } from "node:child_process";
import { existsSync, mkdirSync, mkdtempSync, readdirSync, readFileSync, renameSync, rmSync, writeFileSync } from "node:fs";
import { homedir } from "node:os";
import { join, resolve } from "node:path";

class Launch {
    constructor(argv) {
        const [spec, ...args] = argv;
        const at = spec.lastIndexOf("@");
        this.name = spec.slice(0, at);
        this.version = spec.slice(at + 1);
        this.args = args;
        this.windows = process.platform === "win32";
        this.base = join(resolve(process.env.INFRONTOFX_CACHE || join(homedir(), ".cache", "infrontofx")), "mcp");
        this.folder = join(this.base, `${this.name.replace(/^@/, "").replace("/", "-")}-${this.version}-${process.platform}-${process.arch}`);
    }

    manifest() {
        return join(this.folder, "node_modules", this.name, "package.json");
    }

    install() {
        if (existsSync(this.manifest())) {
            return;
        }
        mkdirSync(this.base, { recursive: true });
        const work = mkdtempSync(join(this.base, "new-"));
        writeFileSync(join(work, "package.json"), JSON.stringify({ private: true, dependencies: { [this.name]: this.version } }));
        const result = spawnSync("npm install --ignore-scripts --no-audit --no-fund --loglevel=error", { cwd: work, shell: true, windowsHide: true, encoding: "utf8" });
        if (result.status !== 0) {
            rmSync(work, { recursive: true, force: true });
            throw new Error(`npm could not install ${this.name}@${this.version}: ${(result.stderr || result.error?.message || "").trim().split("\n")[0]}`);
        }
        try {
            renameSync(work, this.folder);
        } catch (error) {
            rmSync(work, { recursive: true, force: true });
            if (!existsSync(this.manifest())) {
                throw error;
            }
        }
    }

    blender() {
        const roots = [process.env.ProgramFiles && join(process.env.ProgramFiles, "Blender Foundation"), "C:/Tools"].filter(Boolean);
        const number = (name) => Number((/(\d+\.\d+)/.exec(name) || [0, 0])[1]);
        const found = this.windows ? roots.flatMap((root) => {
            try {
                return readdirSync(root).filter((name) => /blender/i.test(name)).sort((a, b) => number(b) - number(a)).map((name) => join(root, name, "blender.exe"));
            } catch {
                return [];
            }
        }) : [];
        return [process.env.BLENDER_PATH, process.env.BLENDER, ...found].filter(Boolean).find((path) => existsSync(path)) || "";
    }

    run() {
        this.install();
        const data = JSON.parse(readFileSync(this.manifest(), "utf8"));
        const short = this.name.split("/").pop();
        const bin = typeof data.bin === "string" ? data.bin : data.bin[short];
        const env = { ...process.env };
        const blender = short.includes("blender") ? this.blender() : "";
        if (blender) {
            env.BLENDER_PATH = blender;
        }
        const child = spawn(process.execPath, [join(this.folder, "node_modules", this.name, bin), ...this.args], { stdio: "inherit", windowsHide: true, env });
        for (const signal of ["SIGINT", "SIGTERM"]) {
            process.on(signal, () => child.kill(signal));
        }
        child.on("error", (error) => {
            console.error(error.message);
            process.exitCode = 1;
        });
        child.on("exit", (code) => {
            process.exitCode = code ?? 1;
        });
    }
}

try {
    new Launch(process.argv.slice(2)).run();
} catch (error) {
    console.error(`infrontofx MCP: ${error.message}`);
    process.exitCode = 1;
}
