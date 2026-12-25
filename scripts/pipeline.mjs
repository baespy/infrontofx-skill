#!/usr/bin/env node
import { spawn, spawnSync } from "node:child_process";
import { createHash } from "node:crypto";
import { existsSync, mkdirSync, readdirSync, readFileSync, statSync, writeFileSync } from "node:fs";
import { homedir, tmpdir } from "node:os";
import { basename, dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { inflateRawSync } from "node:zlib";

class Pipeline {
    constructor(argv) {
        this.argv = argv;
        this.root = join(dirname(fileURLToPath(import.meta.url)), "..");
        this.windows = process.platform === "win32";
        this.cache = resolve(process.env.INFRONTOFX_CACHE || join(tmpdir(), "infrontofx"));
        this.suites = {
            prop: "prop-forge/pipeline/scripts",
            map: "map-forge/pipeline/scripts",
            car: "car-forge/scripts",
            anim: "anim-forge/scripts",
            livery: "car-forge/scripts/livery",
            tools: "tools",
        };
        this.packages = [
            { id: "codewalker.core", version: "1.0.3", sha256: "3de63d8e6e0589e28b1c5d6ce269ddd02a92103c87d0ef3ecdb86c3be8414660", entry: "lib/netstandard2.0/CodeWalker.Core.dll" },
            { id: "sharpdx", version: "4.2.0", sha256: "117126040200faaa118f1312ad5a5b1e7d067c90abf6e726f18b6d1635216fc3", entry: "lib/net45/SharpDX.dll" },
            { id: "sharpdx.mathematics", version: "4.2.0", sha256: "cb107f2b73c7982a31a7f9dd2e74c1c262f7b79e8b40344053a22f2ad8f1d594", entry: "lib/net45/SharpDX.Mathematics.dll" },
        ];
        this.versions = { playwright: "1.66.1", axe: "4.14.1" };
        this.dlls = this.packages.map((item) => basename(item.entry));
    }

    run(command, args) {
        return spawnSync(command, args, { encoding: "utf8", windowsHide: true });
    }

    first(paths) {
        return paths.filter(Boolean).find((path) => existsSync(path)) || "";
    }

    folders(path) {
        try {
            return readdirSync(path).map((name) => join(path, name)).filter((item) => statSync(item).isDirectory());
        } catch {
            return [];
        }
    }

    newest(paths) {
        const number = (path) => Number((/(\d+\.\d+)/.exec(basename(path)) || [0, 0])[1]);
        return paths.sort((a, b) => number(b) - number(a));
    }

    onPath(name) {
        const found = this.run(this.windows ? "where" : "which", [name]);
        return found.status === 0 ? found.stdout.split(/\r?\n/)[0].trim() : "";
    }

    blender() {
        const programs = [process.env.ProgramFiles, process.env["ProgramFiles(x86)"]].filter(Boolean);
        const installed = programs.flatMap((base) => this.newest(this.folders(join(base, "Blender Foundation"))).map((path) => join(path, "blender.exe")));
        const steam = programs.map((base) => join(base, "Steam", "steamapps", "common", "Blender", "blender.exe"));
        return this.first([process.env.BLENDER, ...installed, ...steam]) || this.onPath("blender");
    }

    sollumz(blender) {
        if (!blender) {
            return "";
        }
        const base = this.windows ? join(process.env.APPDATA || "", "Blender Foundation", "Blender") : join(homedir(), ".config", "blender");
        const hits = this.newest(this.folders(base)).flatMap((version) => [
            ...this.folders(join(version, "scripts", "addons")),
            ...this.folders(join(version, "extensions")).filter((repo) => !basename(repo).startsWith(".")).flatMap((repo) => this.folders(repo)),
        ]);
        return hits.find((path) => /sollumz/i.test(basename(path))) || "";
    }

    python() {
        const names = [process.env.INFRONTOFX_PYTHON, "python", "python3", "py"].filter(Boolean);
        return names.find((name) => this.run(name, ["-I", "-c", "import sys; sys.exit(sys.version_info < (3, 9))"]).status === 0) || "";
    }

    modules(python) {
        if (!python) {
            return [];
        }
        const code = "import importlib.util as u; print(','.join(m for m in ('numpy','PIL','scipy','cv2','shapely') if not u.find_spec(m)))";
        return this.run(python, ["-I", "-c", code]).stdout.trim().split(",").filter(Boolean);
    }

    codewalker() {
        const good = (path) => path && this.dlls.every((name) => existsSync(join(path, name)));
        return [process.env.INF_CW_DIR, join(this.root, "tools", "cw"), join(this.cache, "codewalker")].find(good) || "";
    }

    bash() {
        const git = [process.env.ProgramFiles, process.env.LOCALAPPDATA && join(process.env.LOCALAPPDATA, "Programs")].filter(Boolean);
        return this.windows ? this.first(git.map((base) => join(base, "Git", "bin", "bash.exe"))) || "bash" : "bash";
    }

    shell() {
        return ["powershell", "pwsh"].map((name) => this.onPath(name)).find(Boolean) || "";
    }

    compiler() {
        const base = join(process.env.SystemRoot || "C:/Windows", "Microsoft.NET");
        return this.first([process.env.CSC, join(base, "Framework64", "v4.0.30319", "csc.exe"), join(base, "Framework", "v4.0.30319", "csc.exe")]);
    }

    game() {
        const drives = ["C", "D", "E", "F", "G"];
        const tails = ["Program Files (x86)/Steam/steamapps/common/Grand Theft Auto V", "SteamLibrary/steamapps/common/Grand Theft Auto V", "Program Files/Epic Games/GTAV", "Epic Games/GTAV", "Program Files/Rockstar Games/Grand Theft Auto V"];
        const guesses = this.windows ? drives.flatMap((drive) => tails.map((tail) => `${drive}:/${tail}`)) : [];
        return this.first([process.env.INF_GTA_DIR, ...guesses]);
    }

    find() {
        if (!this.found) {
            const blender = this.blender();
            const python = this.python();
            this.found = { python, missing: this.modules(python), blender, sollumz: this.sollumz(blender), codewalker: this.codewalker(), compiler: this.compiler(), game: this.game() };
        }
        return this.found;
    }

    environment() {
        const found = this.find();
        const values = {
            BLENDER: found.blender,
            INF_CW_DIR: found.codewalker,
            CSC: found.compiler,
            INF_GTA_DIR: found.game,
            PROP_SCRIPTS: join(this.root, this.suites.prop),
            INF_SNAPSHOT_ROOT: process.env.INF_SNAPSHOT_ROOT || join(this.cache, "map-snapshot"),
            INFRONTOFX_CACHE: this.cache,
            POWERSHELL_TELEMETRY_OPTOUT: "1",
            PYTHONUTF8: "1",
            PYTHONDONTWRITEBYTECODE: "1",
        };
        const slashes = (value) => value.replace(/\\/g, "/");
        return { ...process.env, ...Object.fromEntries(Object.entries(values).filter(([, value]) => value).map(([key, value]) => [key, slashes(value)])) };
    }

    doctor() {
        const found = this.find();
        const rows = [
            ["Python 3.9+", found.python, "install Python 3 from python.org"],
            ["Python packages", found.python && !found.missing.length ? "ok" : "", `${found.python || "python"} -m pip install numpy pillow scipy opencv-python shapely`],
            ["CodeWalker DLLs", found.codewalker, "node scripts/pipeline.mjs setup"],
            [".NET csc", found.compiler, "Windows only: turn on .NET Framework 4.8"],
            ["Blender", found.blender, "install Blender, or set BLENDER"],
            ["Sollumz", found.sollumz, "install the Sollumz add-on in that Blender"],
            ["browser modules", this.modulesReady() ? join(this.cache, "node") : "", "node scripts/pipeline.mjs setup"],
            ["GTA V folder", found.game, "set INF_GTA_DIR"],
        ];
        for (const [name, value, fix] of rows) {
            console.log(`${value ? "READY  " : "MISSING"} ${name.padEnd(22)} ${value || fix}`);
        }
        const has = (...keys) => keys.every((key) => (key === "modules" ? found.python && !found.missing.length : found[key]));
        const jobs = {
            "build a prop": Boolean(this.shell()) && has("modules", "codewalker", "blender", "sollumz"),
            "place and check a map": has("modules", "codewalker", "compiler", "game"),
            "render or build a map": this.windows && has("modules", "codewalker", "compiler", "game", "blender", "sollumz"),
            "build an animation": Boolean(this.shell()) && has("modules", "codewalker"),
            "check UI, make boards": this.modulesReady(),
            "build a car": this.windows && has("modules", "codewalker", "blender", "sollumz") && Boolean(process.env.CAR_VANILLA),
        };
        console.log(Object.entries(jobs).map(([name, ok]) => `${ok ? "CAN   " : "CANNOT"} ${name}`).join("\n"));
        if (!process.env.CAR_VANILLA) {
            console.log("       cars also need CAR_VANILLA: a folder of your own extracted game cars (car-forge/SKILL.md)");
        }
        return 0;
    }

    unzip(buffer, wanted) {
        const end = buffer.lastIndexOf(Buffer.from([0x50, 0x4b, 5, 6]));
        let offset = buffer.readUInt32LE(end + 16);
        for (let index = 0; index < buffer.readUInt16LE(end + 10); index += 1) {
            const [method, packed] = [buffer.readUInt16LE(offset + 10), buffer.readUInt32LE(offset + 20)];
            const [nameSize, extra, comment, start] = [buffer.readUInt16LE(offset + 28), buffer.readUInt16LE(offset + 30), buffer.readUInt16LE(offset + 32), buffer.readUInt32LE(offset + 42)];
            if (buffer.toString("utf8", offset + 46, offset + 46 + nameSize) === wanted) {
                const data = start + 30 + buffer.readUInt16LE(start + 26) + buffer.readUInt16LE(start + 28);
                const body = buffer.subarray(data, data + packed);
                return method === 0 ? body : inflateRawSync(body);
            }
            offset += 46 + nameSize + extra + comment;
        }
        throw new Error(`${wanted} not in the package`);
    }

    modulesReady() {
        return ["playwright-core", "axe-core"].every((name) => existsSync(join(this.cache, "node", "node_modules", name, "package.json")));
    }

    node() {
        if (this.modulesReady()) {
            return 0;
        }
        const target = join(this.cache, "node");
        mkdirSync(target, { recursive: true });
        writeFileSync(join(target, "package.json"), JSON.stringify({ private: true, dependencies: { "playwright-core": this.versions.playwright, "axe-core": this.versions.axe } }));
        const result = spawnSync("npm install --ignore-scripts --no-audit --no-fund", { cwd: target, encoding: "utf8", windowsHide: true, shell: true });
        console.log(result.status === 0 ? `browser modules are in ${target}` : `npm install failed: ${(result.stderr || "").trim().split("\n")[0]}`);
        return result.status === 0 ? 0 : 1;
    }

    async setup() {
        const modules = this.node();
        const dlls = await this.codewalkerSetup();
        return modules || dlls;
    }

    async codewalkerSetup() {
        const ready = this.codewalker();
        if (ready) {
            console.log(`CodeWalker DLLs are already in ${ready}`);
            return this.build(ready);
        }
        const target = join(this.cache, "codewalker");
        mkdirSync(target, { recursive: true });
        for (const item of this.packages) {
            const url = `https://api.nuget.org/v3-flatcontainer/${item.id}/${item.version}/${item.id}.${item.version}.nupkg`;
            const response = await fetch(url);
            if (!response.ok) {
                throw new Error(`${url} answered ${response.status}`);
            }
            const body = Buffer.from(await response.arrayBuffer());
            if (createHash("sha256").update(body).digest("hex") !== item.sha256) {
                throw new Error(`${item.id} ${item.version} does not match the known checksum; nothing was written`);
            }
            writeFileSync(join(target, basename(item.entry)), this.unzip(body, item.entry));
            console.log(`saved ${basename(item.entry)} (${item.id} ${item.version})`);
        }
        console.log(`CodeWalker DLLs are in ${target}`);
        return this.build(target);
    }

    build(target) {
        const compiler = this.compiler();
        if (!compiler) {
            console.log("C# tools not built: .NET Framework csc.exe not found (Windows only)");
            return 0;
        }
        const source = join(this.root, "tools", "cw");
        const references = [join(dirname(compiler), "netstandard.dll"), ...this.dlls.map((name) => join(target, name))].map((path) => `-r:${path.replace(/\\/g, "/")}`);
        let failed = 0;
        for (const name of readdirSync(source).filter((item) => item.endsWith(".cs"))) {
            const output = join(target, name.replace(/\.cs$/, ".exe"));
            if (existsSync(output) && statSync(output).mtimeMs >= statSync(join(source, name)).mtimeMs) {
                continue;
            }
            const result = this.run(compiler, ["-nologo", "-optimize", "-nowarn:1701,1702", ...references, `-out:${output.replace(/\\/g, "/")}`, join(source, name)]);
            failed += result.status === 0 ? 0 : 1;
            console.log(result.status === 0 ? `built ${basename(output)}` : `could not build ${name}: ${(result.stdout + result.stderr).trim().split("\n")[0]}`);
        }
        return failed ? 1 : 0;
    }

    servers() {
        return ["infrontofx-blender", "infrontofx-nui"].map((plugin) => {
            const folder = join(this.root, "plugins", plugin);
            const [name, server] = Object.entries(JSON.parse(readFileSync(join(folder, ".claude-plugin", "plugin.json"), "utf8")).mcpServers)[0];
            return { plugin, name, args: server.args.map((item) => item.replace("${CLAUDE_PLUGIN_ROOT}", folder)) };
        });
    }

    talk(server) {
        return new Promise((done) => {
            const started = Date.now();
            const child = spawn(process.execPath, server.args, { env: this.environment(), stdio: ["pipe", "pipe", "pipe"], windowsHide: true });
            let text = "";
            let noise = "";
            const finish = (result) => {
                clearTimeout(timer);
                child.kill();
                done({ ...server, ms: Date.now() - started, ...result });
            };
            const timer = setTimeout(() => finish({ error: `no answer in 90 s ${noise.trim().split("\n")[0]}` }), 90000);
            const send = (message) => child.stdin.write(`${JSON.stringify({ jsonrpc: "2.0", ...message })}\n`);
            child.stdin.on("error", () => {});
            child.stderr.on("data", (chunk) => { noise += chunk; });
            child.on("error", (error) => finish({ error: error.message }));
            child.on("exit", (code) => finish({ error: `stopped with code ${code}: ${noise.trim().split("\n")[0]}` }));
            child.stdout.on("data", (chunk) => {
                text += chunk;
                const lines = text.split("\n");
                text = lines.pop();
                for (const line of lines.filter((item) => item.trim())) {
                    const message = JSON.parse(line);
                    if (message.id === 1) {
                        server.version = message.result.serverInfo.version;
                        send({ method: "notifications/initialized" });
                        send({ id: 2, method: "tools/list" });
                    } else if (message.id === 2) {
                        finish({ tools: message.result.tools.length, size: JSON.stringify(message.result.tools).length });
                    }
                }
            });
            send({ id: 1, method: "initialize", params: { protocolVersion: "2025-06-18", capabilities: {}, clientInfo: { name: "infrontofx-check", version: "1" } } });
        });
    }

    async mcp(action) {
        const servers = this.servers();
        const blender = servers[0];
        if (["bridge", "launch"].includes(action)) {
            const verb = action === "bridge" ? "install" : "launch";
            return spawnSync(process.execPath, [...blender.args, verb], { stdio: "inherit", env: this.environment(), windowsHide: true }).status ?? 1;
        }
        const results = await Promise.all(servers.map((server) => this.talk(server)));
        for (const item of results) {
            console.log(item.error ? `MISSING ${item.name.padEnd(20)} ${item.error}` : `READY   ${item.name.padEnd(20)} ${item.version}, ${item.tools} tools, ${Math.round(item.size / 1024)} KB of descriptions, answered in ${item.ms} ms`);
        }
        const bridge = spawnSync(process.execPath, [...blender.args, "doctor"], { encoding: "utf8", env: this.environment(), windowsHide: true });
        console.log(`\nBlender side:\n${`${bridge.stdout}${bridge.stderr}`.trim()}`);
        console.log(bridge.status === 0 ? "" : "\nlive Blender: node scripts/pipeline.mjs mcp bridge (once), or mcp launch (opens Blender with the bridge, installs nothing)");
        return results.some((item) => item.error) ? 1 : 0;
    }

    list(suite) {
        const names = readdirSync(join(this.root, this.suites[suite])).filter((name) => /\.(py|ps1|sh|mjs)$/.test(name));
        console.log(`${suite}: ${names.join(" ")}`);
        return 0;
    }

    start(suite, name, args) {
        const folder = join(this.root, this.suites[suite]);
        const script = this.first(["", ".py", ".sh", ".ps1", ".mjs"].map((tail) => join(folder, name + tail)).filter((path) => existsSync(path) && statSync(path).isFile()));
        if (!script) {
            console.error(`no script "${name}" in ${suite}`);
            this.list(suite);
            return 2;
        }
        const found = this.find();
        const options = { stdio: "inherit", env: this.environment(), windowsHide: true };
        const slash = script.replace(/\\/g, "/");
        const code = script.endsWith(".py") ? readFileSync(script, "utf8") : "";
        const inBlender = /^(import bpy|from bpy)\b/m.test(code) && !code.slice(0, 6000).includes(`python -I ${basename(script)}`);
        const commands = {
            py: inBlender ? [found.blender, ["-b", "--factory-startup", "--python-exit-code", "1", "-P", slash, "--", ...args]] : [found.python, ["-I", "-X", "utf8", slash, ...args]],
            mjs: [process.execPath, [script, ...args]],
            sh: [this.bash(), [slash, ...args]],
            ps1: [this.shell() || "powershell", ["-NoProfile", "-ExecutionPolicy", "Bypass", "-File", script, ...args]],
        };
        const [command, rest] = commands[script.split(".").pop()];
        if (!command) {
            console.error(`${inBlender ? "Blender" : "Python"} not found: node scripts/pipeline.mjs doctor`);
            return 2;
        }
        const result = spawnSync(command, rest, options);
        if (result.error) {
            console.error(String(result.error.message));
        }
        return result.status ?? 1;
    }

    async test(name) {
        if (["prop", "anim", "car"].includes(name)) {
            return this.start(name, "selftest", []);
        }
        const work = join(this.cache, "pipeline-test");
        mkdirSync(work, { recursive: true });
        const python = this.find().python;
        const folder = join(this.root, this.suites.map);
        const jobs = [["region_selftest"], ["lodlights_selftest", join(work, "lodlights")], ["game_check_selftest"], ["selftest", join(work, "map")]];
        const results = await Promise.all(jobs.map(([name, ...args]) => new Promise((done) => {
            const child = spawn(python, ["-I", "-X", "utf8", join(folder, `${name}.py`), ...args], { env: this.environment(), windowsHide: true });
            let text = "";
            child.stdout.on("data", (chunk) => { text += chunk; });
            child.stderr.on("data", (chunk) => { text += chunk; });
            child.on("error", (error) => done({ name, ok: false, text: error.message }));
            child.on("close", (code) => done({ name, ok: code === 0, text }));
        })));
        for (const { name, ok, text } of results) {
            const lines = text.trim().split("\n");
            console.log(`${ok ? "ok  " : "FAIL"} ${name}: ${(ok ? lines.slice(-1) : lines.slice(-15)).join("\n").slice(0, ok ? 200 : 3000)}`);
        }
        const failed = results.filter((item) => !item.ok).length;
        console.log(`PIPELINE_TEST ${failed ? `${failed} failed` : "ok"} (${results.length})`);
        return failed ? 1 : 0;
    }

    async main() {
        const [first, name, ...args] = this.argv;
        const commands = { doctor: () => this.doctor(), setup: () => this.setup(), test: () => this.test(name), mcp: () => this.mcp(name) };
        if (commands[first]) {
            return commands[first]();
        }
        if (this.suites[first]) {
            return name ? this.start(first, name, args) : this.list(first);
        }
        console.log("node scripts/pipeline.mjs doctor | setup | test [prop|anim|car] | mcp [bridge|launch]\nnode scripts/pipeline.mjs <prop|map|car|livery|anim|tools> [script] [arguments]");
        return first ? 2 : 0;
    }
}

new Pipeline(process.argv.slice(2)).main().then((code) => {
    process.exitCode = code;
}, (error) => {
    console.error(error.message);
    process.exitCode = 1;
});
