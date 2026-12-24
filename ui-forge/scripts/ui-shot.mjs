#!/usr/bin/env node
import { spawn } from "node:child_process";
import { createServer } from "node:http";
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, statSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, extname, join, resolve, sep } from "node:path";
import { fileURLToPath } from "node:url";

class UiShot {
    constructor(argv) {
        this.root = argv[0] && !argv[0].startsWith("--") ? resolve(argv[0]) : "";
        this.scenarioPath = this.option(argv, "--scenario");
        this.cache = resolve(process.env.INFRONTOFX_CACHE || join(tmpdir(), "infrontofx"));
        this.out = resolve(this.option(argv, "--out") || join(this.cache, "ui-shots"));
        this.only = this.option(argv, "--only");
        this.chromePath = this.option(argv, "--chrome") || process.env.CHROME_PATH || "";
        this.resource = "ui-shot-preview";
        this.sizes = { "1080p": [1920, 1080], "720p": [1280, 720], "1440p": [2560, 1440], "4k": [3840, 2160], "ultrawide": [3440, 1440] };
        this.scenes = { bright: { r: 214, g: 230, b: 242, a: 1 }, dark: { r: 14, g: 17, b: 24, a: 1 } };
        this.types = { ".html": "text/html", ".css": "text/css", ".js": "text/javascript", ".mjs": "text/javascript", ".json": "application/json", ".svg": "image/svg+xml", ".png": "image/png", ".jpg": "image/jpeg", ".webp": "image/webp", ".woff": "font/woff", ".woff2": "font/woff2", ".ttf": "font/ttf", ".ogg": "audio/ogg", ".mp3": "audio/mpeg" };
        this.craft = {
            R1: ["warn", "one-action", "more than one filled action in one group; fill the main one, make the rest quiet"],
            R2: ["info", "hit-area", "control is smaller than 32x32 (a compact icon may be 24x24)"],
            R4: ["info", "pure-black", "pure black fill or text, or pure white body text on a dark panel"],
            R5: ["warn", "font-families", "more than two font families"],
            R6: ["warn", "table-numbers", "number column or list row is not aligned (right-aligned tabular numbers, one line, ellipsis)"],
            R9: ["warn", "selected-item", "the selected item differs by fewer than two cues, or the nav uses more than two hues"],
        };
        this.density = { D1: "loud filled actions", D2: "tabs in one row", D3: "chips and badges", D4: "surfaces nested three deep", D5: "font sizes", D6: "muted sub-lines" };
        this.metrics = [];
        this.pending = new Map();
        this.sequence = 0;
        this.findings = [];
        this.shots = [];
        this.posts = [];
        this.callbacks = {};
        this.label = "";
    }

    option(argv, name) {
        const index = argv.indexOf(name);
        return index >= 0 ? argv[index + 1] || "" : "";
    }

    sleep(ms) {
        return new Promise((done) => setTimeout(done, ms));
    }

    add(severity, rule, message) {
        const key = `${severity}|${rule}|${message}`;
        const known = this.findings.find((item) => item.key === key);
        if (known) {
            if (!known.where.includes(this.label)) {
                known.where.push(this.label);
            }
            return;
        }
        this.findings.push({ key, severity, rule, message, where: [this.label] });
    }

    findChrome() {
        const roots = [process.env.ProgramFiles, process.env["ProgramFiles(x86)"], process.env.LOCALAPPDATA].filter(Boolean);
        const windows = roots.flatMap((root) => [join(root, "Google", "Chrome", "Application", "chrome.exe"), join(root, "Microsoft", "Edge", "Application", "msedge.exe")]);
        const other = ["/opt/pw-browsers/chromium", "/usr/bin/google-chrome", "/usr/bin/chromium", "/usr/bin/chromium-browser", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"];
        return [this.chromePath, ...windows, ...other].filter(Boolean).find((path) => existsSync(path) && statSync(path).isFile());
    }

    isServed(pathname) {
        const file = resolve(join(this.root, decodeURIComponent(pathname)));
        return file.startsWith(this.root + sep) && existsSync(file) && statSync(file).isFile();
    }

    async serve() {
        this.server = createServer((request, response) => {
            const name = new URL(request.url, "http://local").pathname;
            if (!this.isServed(name)) {
                response.writeHead(404).end();
                return;
            }
            const file = resolve(join(this.root, decodeURIComponent(name)));
            response.writeHead(200, { "Content-Type": this.types[extname(file).toLowerCase()] || "application/octet-stream" });
            response.end(readFileSync(file));
        });
        await new Promise((done) => this.server.listen(0, "127.0.0.1", done));
        this.origin = `http://127.0.0.1:${this.server.address().port}`;
    }

    async launch() {
        const chrome = this.findChrome();
        if (!chrome) {
            throw new Error("Chrome or Edge not found; pass --chrome <path>");
        }
        mkdirSync(this.cache, { recursive: true });
        this.profile = mkdtempSync(join(this.cache, "ui-shot-"));
        const args = ["--headless=new", "--remote-debugging-port=0", `--user-data-dir=${this.profile}`, "--no-first-run", "--no-default-browser-check", "--disable-web-security", "--disable-extensions", "--disable-background-networking", "--disable-component-update", "--disable-background-timer-throttling", "--disable-backgrounding-occluded-windows", "--disable-renderer-backgrounding", "--hide-scrollbars", "--mute-audio", "--force-device-scale-factor=1"];
        if (process.platform === "linux") {
            args.push("--no-sandbox");
        }
        this.browser = spawn(chrome, [...args, "about:blank"], { stdio: ["ignore", "ignore", "pipe"] });
        const port = await new Promise((done, fail) => {
            let text = "";
            const timer = setTimeout(() => fail(new Error("browser did not start in 20 s")), 20000);
            this.browser.once("exit", () => fail(new Error("browser closed while starting")));
            this.browser.stderr.on("data", (chunk) => {
                text += chunk;
                const match = /DevTools listening on ws:\/\/127\.0\.0\.1:(\d+)/.exec(text);
                if (match) {
                    clearTimeout(timer);
                    done(match[1]);
                }
            });
        });
        this.port = port;
        const version = await (await fetch(`http://127.0.0.1:${port}/json/version`)).json();
        await this.connect(version.webSocketDebuggerUrl);
    }

    async connect(url) {
        this.socket = new WebSocket(url);
        await new Promise((done, fail) => {
            this.socket.onopen = done;
            this.socket.onerror = () => fail(new Error("cannot reach the browser"));
        });
        this.socket.onmessage = (event) => this.receive(JSON.parse(event.data));
    }

    async tab() {
        const tab = Object.create(this);
        Object.assign(tab, { pending: new Map(), sequence: 0, posts: [], callbacks: {}, label: "" });
        const target = await this.send("Target.createTarget", { url: "about:blank", newWindow: true });
        await tab.connect(`ws://127.0.0.1:${this.port}/devtools/page/${target.targetId}`);
        await tab.send("Page.enable");
        await tab.send("Runtime.enable");
        await tab.send("Fetch.enable", { patterns: [{ urlPattern: "*" }] });
        await tab.send("Emulation.setFocusEmulationEnabled", { enabled: true });
        await tab.send("Page.addScriptToEvaluateOnNewDocument", { source: `window.GetParentResourceName = () => ${JSON.stringify(this.resource)};` });
        return tab;
    }

    send(method, params = {}) {
        const id = ++this.sequence;
        return new Promise((done, fail) => {
            this.pending.set(id, { done, fail, method });
            this.socket.send(JSON.stringify({ id, method, params }));
        });
    }

    receive(message) {
        if (message.id) {
            const call = this.pending.get(message.id);
            this.pending.delete(message.id);
            if (message.error) {
                call.fail(new Error(`${call.method}: ${message.error.message}`));
            } else {
                call.done(message.result);
            }
            return;
        }
        const data = message.params;
        if (message.method === "Runtime.exceptionThrown") {
            const detail = data.exceptionDetails;
            this.add("error", "page-error", (detail.exception?.description || detail.text).split("\n")[0]);
        } else if (message.method === "Runtime.consoleAPICalled" && data.type === "error") {
            this.add("warn", "console-error", data.args.map((arg) => arg.value ?? arg.description ?? "").join(" ").slice(0, 200));
        } else if (message.method === "Page.javascriptDialogOpening") {
            this.add("error", "browser-dialog", `page opens a browser ${data.type}; it freezes NUI`);
            this.send("Page.handleJavaScriptDialog", { accept: true }).catch(() => {});
        } else if (message.method === "Fetch.requestPaused") {
            this.intercept(data).catch(() => {});
        }
    }

    async intercept(data) {
        const url = new URL(data.request.url);
        if (url.origin === this.origin && !this.isServed(url.pathname) && url.pathname !== "/favicon.ico") {
            this.add("error", "missing-file", `page asks for ${url.pathname}, not in the html folder`);
        }
        if (url.origin === this.origin || ["data:", "blob:"].includes(url.protocol)) {
            await this.send("Fetch.continueRequest", { requestId: data.requestId });
            return;
        }
        if (url.hostname.startsWith("cfx-nui-") && url.hostname !== `cfx-nui-${this.resource}`) {
            this.add("info", "other-resource", `page uses ${url.hostname}${url.pathname}; shown here as a grey square, check it in game`);
            await this.send("Fetch.fulfillRequest", {
                requestId: data.requestId,
                responseCode: 200,
                responseHeaders: [{ name: "Content-Type", value: "image/svg+xml" }, { name: "Access-Control-Allow-Origin", value: "*" }],
                body: Buffer.from('<svg xmlns="http://www.w3.org/2000/svg" width="128" height="128"><rect width="128" height="128" rx="16" fill="#8a8f98"/></svg>').toString("base64"),
            });
            return;
        }
        if (url.hostname !== this.resource && url.hostname !== `cfx-nui-${this.resource}`) {
            this.add("error", "remote-request", `page loads ${url.protocol}//${url.hostname}${url.pathname}; ship the file with the resource`);
            await this.send("Fetch.failRequest", { requestId: data.requestId, errorReason: "BlockedByClient" });
            return;
        }
        const name = url.pathname.slice(1);
        const reply = this.callbacks[name] || {};
        this.posts.push({ name, body: data.request.postData || "" });
        await new Promise((done) => setTimeout(done, Number(reply.delay) || 0).unref());
        if (reply.fail) {
            await this.send("Fetch.failRequest", { requestId: data.requestId, errorReason: "Failed" });
            return;
        }
        await this.send("Fetch.fulfillRequest", {
            requestId: data.requestId,
            responseCode: Number(reply.status) || 200,
            responseHeaders: [{ name: "Content-Type", value: "application/json" }, { name: "Access-Control-Allow-Origin", value: "*" }],
            body: Buffer.from(JSON.stringify(reply.body ?? {})).toString("base64"),
        });
    }

    async evaluate(fn, ...args) {
        const result = await this.send("Runtime.evaluate", { expression: `(${fn})(...${JSON.stringify(args)})`, awaitPromise: true, returnByValue: true });
        if (result.exceptionDetails) {
            throw new Error(result.exceptionDetails.exception?.description || result.exceptionDetails.text);
        }
        return result.result.value;
    }

    async settle() {
        await this.evaluate(async () => {
            await document.fonts.ready;
            await Promise.all([...document.images].filter((image) => image.src && !image.complete).map((image) => new Promise((done) => {
                image.onload = done;
                image.onerror = done;
                setTimeout(done, 2000);
            })));
            const finite = document.getAnimations().filter((item) => item.effect && item.effect.getComputedTiming().endTime !== Infinity);
            await Promise.race([Promise.allSettled(finite.map((item) => item.finished)), new Promise((done) => setTimeout(done, 2500))]);
        });
        await this.sleep(60);
    }

    async point(selector) {
        for (let attempt = 0; attempt < 20; attempt++) {
            const spot = await this.evaluate((query) => {
                const node = [...document.querySelectorAll(query)].find((item) => item.getClientRects().length > 0);
                if (!node) {
                    return null;
                }
                node.scrollIntoView({ block: "nearest", inline: "nearest" });
                const box = node.getBoundingClientRect();
                const x = box.left + box.width / 2;
                const y = box.top + box.height / 2;
                const top = document.elementFromPoint(x, y);
                return { x, y, covered: Boolean(top && top !== node && !node.contains(top) && !top.contains(node)) };
            }, selector);
            if (spot) {
                if (spot.covered) {
                    this.add("warn", "covered", `${selector} is under another element at its centre`);
                }
                return spot;
            }
            await this.sleep(50);
        }
        this.add("error", "missing-selector", `no visible element for ${selector}`);
        return null;
    }

    async mouse(type, spot, buttons = 0) {
        await this.send("Input.dispatchMouseEvent", { type, x: spot.x, y: spot.y, button: type === "mouseMoved" ? "none" : "left", buttons, clickCount: type === "mouseMoved" ? 0 : 1 });
    }

    async step(step) {
        if (step.wait) {
            await this.sleep(step.wait);
        }
        if (step.send) {
            await this.evaluate((message) => window.postMessage(message, "*"), step.send);
        }
        for (const action of ["hover", "press", "click"]) {
            if (!step[action]) {
                continue;
            }
            const spot = await this.point(step[action]);
            if (!spot) {
                return;
            }
            await this.mouse("mouseMoved", spot);
            if (action !== "hover") {
                await this.mouse("mousePressed", spot, 1);
            }
            if (action === "click") {
                await this.mouse("mouseReleased", spot);
            }
        }
        if (step.type !== undefined) {
            if (step.into) {
                await this.step({ click: step.into });
                await this.evaluate(() => document.activeElement && document.activeElement.select && document.activeElement.select());
            }
            await this.send("Input.insertText", { text: String(step.type) });
        }
        if (step.key) {
            const codes = { Escape: 27, Enter: 13, Tab: 9, Backspace: 8, ArrowUp: 38, ArrowDown: 40, ArrowLeft: 37, ArrowRight: 39 };
            const code = codes[step.key] || step.key.toUpperCase().charCodeAt(0);
            for (const type of ["keyDown", "keyUp"]) {
                await this.send("Input.dispatchKeyEvent", { type, key: step.key, code: codes[step.key] ? step.key : `Key${step.key.toUpperCase()}`, windowsVirtualKeyCode: code });
            }
        }
        await this.sleep(40);
    }

    measure() {
        return this.evaluate((scene) => {
            const list = [];
            const push = (severity, rule, message) => list.push({ severity, rule, message });
            const name = (node) => {
                const id = node.id ? `#${node.id}` : "";
                const classes = typeof node.className === "string" && node.className.trim() ? `.${node.className.trim().split(/\s+/).slice(0, 2).join(".")}` : "";
                return node.tagName.toLowerCase() + (id || classes);
            };
            const parse = (value) => {
                const part = /rgba?\(([^)]+)\)/.exec(value);
                if (!part) {
                    return null;
                }
                const [r, g, b, a = 1] = part[1].split(/[\s,/]+/).filter(Boolean).map(Number);
                return { r, g, b, a };
            };
            const over = (top, under) => ({ r: top.r * top.a + under.r * (1 - top.a), g: top.g * top.a + under.g * (1 - top.a), b: top.b * top.a + under.b * (1 - top.a), a: 1 });
            const light = (colour) => {
                const [r, g, b] = [colour.r, colour.g, colour.b].map((value) => {
                    const unit = value / 255;
                    return unit <= 0.03928 ? unit / 12.92 : ((unit + 0.055) / 1.055) ** 2.4;
                });
                return 0.2126 * r + 0.7152 * g + 0.0722 * b;
            };
            const scale = Math.min(innerWidth / 1920, innerHeight / 1080);
            const chainOf = (node) => {
                const chain = [];
                for (let item = node; item; item = item.parentElement) {
                    chain.push([item, getComputedStyle(item)]);
                }
                return chain;
            };
            let painted = 0;
            const area = { left: innerWidth, top: innerHeight, right: 0, bottom: 0 };
            for (const node of document.body.querySelectorAll("*")) {
                const box = node.getBoundingClientRect();
                const style = getComputedStyle(node);
                if (box.width < 1 || box.height < 1 || style.visibility === "hidden") {
                    continue;
                }
                const chain = chainOf(node);
                const opacity = chain.reduce((total, [, item]) => total * Number(item.opacity), 1);
                if (opacity < 0.05) {
                    continue;
                }
                const text = [...node.childNodes].filter((child) => child.nodeType === 3).map((child) => child.textContent.trim()).join(" ").trim();
                const control = node.matches("button, input, select, textarea, [role=button]");
                const colour = parse(style.backgroundColor);
                if (text || control || (colour && colour.a > 0.02) || style.backgroundImage !== "none" || node.matches("img, svg, canvas, video")) {
                    painted++;
                    if (box.width < innerWidth * 0.98 || box.height < innerHeight * 0.98) {
                        area.left = Math.max(0, Math.min(area.left, box.left));
                        area.top = Math.max(0, Math.min(area.top, box.top));
                        area.right = Math.min(innerWidth, Math.max(area.right, box.right));
                        area.bottom = Math.min(innerHeight, Math.max(area.bottom, box.bottom));
                    }
                }
                const scrolls = chain.slice(1).some(([item, itemStyle]) => /auto|scroll|hidden|clip/.test(itemStyle.overflowY + itemStyle.overflowX) && item !== document.body && item !== document.documentElement);
                if ((text || control) && !scrolls && (box.left < -1 || box.top < -1 || box.right > innerWidth + 1 || box.bottom > innerHeight + 1)) {
                    push("error", "off-screen", `${name(node)} leaves the screen`);
                }
                if (control && !node.matches("[type=range], [type=checkbox], [type=radio]") && Math.min(box.width, box.height) / scale < 24) {
                    push("warn", "small-target", `${name(node)} is ${Math.round(box.width / scale)}x${Math.round(box.height / scale)}; clickable parts need 24 or more`);
                }
                if (!text) {
                    continue;
                }
                const size = parseFloat(style.fontSize) / scale;
                if (size < 9.4) {
                    push("warn", "small-text", `${name(node)} renders at ${size.toFixed(1)}; 9.5 is the smallest readable size`);
                }
                if (/hidden|clip/.test(style.overflowX) && node.scrollWidth > node.clientWidth + 1) {
                    push(style.textOverflow === "ellipsis" ? "info" : "warn", "clipped-text", `${name(node)} cuts "${text.slice(0, 40)}"`);
                }
                if (/hidden|clip/.test(style.overflowY) && node.scrollHeight > node.clientHeight + 3) {
                    push(style.webkitLineClamp !== "none" ? "info" : "warn", "clipped-text", `${name(node)} cuts the height of "${text.slice(0, 40)}"`);
                }
                const painter = chain.findIndex(([, itemStyle]) => (parse(itemStyle.backgroundColor)?.a || 0) > 0.02 || itemStyle.backgroundImage !== "none");
                if (painter >= 0 && !chain.slice(0, painter).some(([, itemStyle]) => /absolute|fixed/.test(itemStyle.position))) {
                    const range = document.createRange();
                    range.selectNodeContents(node);
                    const words = range.getBoundingClientRect();
                    const frame = chain[painter][0].getBoundingClientRect();
                    const visible = !/hidden|clip|auto|scroll/.test(style.overflowX);
                    if (visible && (words.right > frame.right + 2 || words.left < frame.left - 2)) {
                        push("warn", "text-overflow", `${name(node)} "${text.slice(0, 40)}" runs out of ${name(chain[painter][0])}`);
                    }
                }
                for (const [item, itemStyle] of chain.slice(1)) {
                    if (/auto|scroll/.test(itemStyle.overflowY + itemStyle.overflowX)) {
                        break;
                    }
                    if (item === document.body || !/hidden|clip/.test(itemStyle.overflowY + itemStyle.overflowX)) {
                        continue;
                    }
                    const frame = item.getBoundingClientRect();
                    if (box.bottom > frame.bottom + 3 || box.top < frame.top - 3 || box.right > frame.right + 3 || box.left < frame.left - 3) {
                        push("warn", "clipped-text", `${name(item)} cuts off ${name(node)} "${text.slice(0, 40)}"`);
                        break;
                    }
                }
                if (node.closest(":disabled, [aria-disabled=true]")) {
                    continue;
                }
                if (chain.some(([, item]) => item.backgroundImage !== "none" && !item.backgroundImage.startsWith("radial-gradient(circle at"))) {
                    if (!list.some((item) => item.rule === "contrast-by-eye")) {
                        push("info", "contrast-by-eye", "some text sits on an image or gradient and was not measured; check it by eye");
                    }
                    continue;
                }
                const back = chain.reverse().reduce((under, [, item]) => {
                    const layer = parse(item.backgroundColor);
                    return layer ? over(layer, under) : under;
                }, scene);
                const front = parse(style.color);
                if (!front) {
                    continue;
                }
                front.a *= opacity;
                const pair = [light(over(front, back)), light(back)].sort((a, b) => b - a);
                const ratio = (pair[0] + 0.05) / (pair[1] + 0.05);
                const large = size >= 24 || (size >= 18.5 && Number(style.fontWeight) >= 700);
                if (ratio < 3) {
                    push("warn", "low-contrast", `${name(node)} is ${(Math.floor(ratio * 100) / 100).toFixed(2)}:1; raise it to 3 or more`);
                } else if (ratio < 4.5 && !large) {
                    push("info", "soft-contrast", `${name(node)} is ${(Math.floor(ratio * 100) / 100).toFixed(2)}:1; keep only for secondary text`);
                }
            }
            const loops = document.getAnimations().filter((item) => item.effect && item.effect.getComputedTiming().endTime === Infinity && item.playState === "running").length;
            return { list, painted, loops, area };
        }, this.scenes[this.scene]);
    }

    async audit(state) {
        const folder = join(dirname(fileURLToPath(import.meta.url)), "measure");
        const run = async (file) => {
            const result = await this.send("Runtime.evaluate", { expression: readFileSync(join(folder, file), "utf8"), awaitPromise: true, returnByValue: true });
            return result.exceptionDetails ? null : JSON.parse(result.result.value);
        };
        const craft = await run("craft-check.js");
        const density = await run("density-check.js");
        if (!craft || !density) {
            this.add("info", "audit-failed", "the craft and clutter measurement did not run on this page");
            return;
        }
        for (const [key, [severity, rule, message]] of Object.entries(this.craft)) {
            for (const item of (craft[key] || []).slice(0, 4)) {
                this.add(severity, rule, `${message}: ${typeof item === "string" ? item : JSON.stringify(item)}`.slice(0, 260));
            }
        }
        for (const key of density.fail) {
            const names = (density.items[key] || density.sizes || []).slice(0, 4).join(", ");
            this.add("warn", "clutter", `${this.density[key]}: ${density.counts[key]}, limit ${density.limits[key]}${names ? ` (${names})` : ""}`.slice(0, 260));
        }
        this.metrics.push({ state: state.name, craft: craft.counts, density: density.counts, over: density.fail });
    }

    async capture({ state, sizeName, scene, order }) {
        const [width, height] = this.sizes[sizeName];
        this.label = `${state.name}@${sizeName}/${scene}`;
        this.scene = scene;
        this.callbacks = { ...this.scenario.callbacks, ...state.callbacks };
        this.posts = [];
        await this.send("Emulation.setDeviceMetricsOverride", { width, height, deviceScaleFactor: 1, mobile: false });
        await this.send("Emulation.setDefaultBackgroundColorOverride", { color: this.scenes[scene] });
        await this.send("Input.dispatchMouseEvent", { type: "mouseMoved", x: 1, y: 1, button: "none" });
        await this.send("Page.navigate", { url: `${this.origin}/${this.scenario.page || "index.html"}` });
        for (let attempt = 0; attempt < 60; attempt++) {
            const ready = await this.evaluate(() => location.href !== "about:blank" && document.readyState === "complete").catch(() => false);
            if (ready && (this.posts.some((post) => post.name === "uiReady") || attempt >= 30)) {
                break;
            }
            await this.sleep(50);
        }
        if (!this.posts.some((post) => post.name === "uiReady")) {
            this.add("warn", "no-ui-ready", "page never posted uiReady within 1.5 s");
        }
        const messages = [state.message || this.scenario.open].flat().filter(Boolean);
        for (const message of messages) {
            await this.evaluate((item) => window.postMessage(item, "*"), message);
        }
        await this.settle();
        for (const step of state.steps || []) {
            await this.step(step);
        }
        await this.settle();
        const measured = await this.measure();
        for (const item of measured.list) {
            this.add(item.severity, item.rule, item.message);
        }
        if (!state.closed && sizeName === "1080p" && scene === "bright") {
            await this.audit(state);
        }
        if (state.closed && measured.painted > 0) {
            this.add("error", "still-painting", `${measured.painted} elements stay visible after closing; hide the root with display none`);
        }
        if (!state.closed && measured.painted === 0) {
            this.add("error", "blank", "nothing is visible; check the open message and the console");
        }
        if (measured.loops > 0) {
            this.add("info", "infinite-motion", `${measured.loops} endless animation(s) running`);
        }
        for (const expected of state.posts || []) {
            if (!this.posts.some((post) => post.name === expected)) {
                this.add("error", "missing-post", `state expects the page to post ${expected}`);
            }
        }
        const image = await this.send("Page.captureScreenshot", { format: "png" });
        const file = `${state.name}_${sizeName}_${scene}.png`;
        writeFileSync(join(this.out, file), Buffer.from(image.data, "base64"));
        this.shots.push({ order, file, label: this.label, width, height, area: measured.area, posts: this.posts.map((post) => `${post.name} ${post.body}`.trim()) });
    }

    cell(shot) {
        const empty = shot.area.right <= shot.area.left;
        const margin = shot.height * 0.04;
        const left = empty ? 0 : Math.max(0, shot.area.left - margin);
        const top = empty ? 0 : Math.max(0, shot.area.top - margin);
        const width = empty ? shot.width : Math.min(shot.width, shot.area.right + margin) - left;
        const height = empty ? shot.height : Math.min(shot.height, shot.area.bottom + margin) - top;
        const zoom = Math.min(650 / width, 560 / height);
        const source = readFileSync(join(this.out, shot.file)).toString("base64");
        return `<figure><div style="width:${width * zoom}px;height:${height * zoom}px"><img style="width:${shot.width * zoom}px;left:${-left * zoom}px;top:${-top * zoom}px" src="data:image/png;base64,${source}"></div><figcaption>${shot.label.replace(/[<&]/g, "")}</figcaption></figure>`;
    }

    async quit() {
        if (!this.browser) {
            return;
        }
        const gone = new Promise((done) => this.browser.once("exit", done));
        this.send("Browser.close").catch(() => {});
        if (await Promise.race([gone.then(() => false), this.sleep(3000).then(() => true)])) {
            this.browser.kill("SIGKILL");
            await gone;
        }
        try {
            rmSync(this.profile, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 });
        } catch {
            console.log(`temporary browser profile left at ${this.profile}`);
        }
    }

    async sheets() {
        for (let page = 0; page * 12 < this.shots.length; page++) {
            await this.sheet(this.shots.slice(page * 12, page * 12 + 12), page === 0 ? "sheet.png" : `sheet-${page + 1}.png`);
        }
    }

    async sheet(shots, file) {
        const html = `<!DOCTYPE html><style>body{margin:0;background:#333;color:#fff;font:15px sans-serif;display:grid;grid-template-columns:repeat(3,650px);gap:8px;padding:8px;width:1966px;align-items:end}figure{margin:0}figure div{position:relative;overflow:hidden}img{position:absolute;display:block}figcaption{height:22px}</style>${shots.map((shot) => this.cell(shot)).join("")}`;
        await this.send("Page.navigate", { url: "about:blank" });
        await this.sleep(150);
        const tree = await this.send("Page.getFrameTree");
        await this.send("Emulation.setDeviceMetricsOverride", { width: 1982, height: 100, deviceScaleFactor: 1, mobile: false });
        await this.send("Page.setDocumentContent", { frameId: tree.frameTree.frame.id, html });
        await this.settle();
        const height = await this.evaluate(() => document.documentElement.scrollHeight);
        await this.send("Emulation.setDeviceMetricsOverride", { width: 1982, height, deviceScaleFactor: 1, mobile: false });
        const image = await this.send("Page.captureScreenshot", { format: "png" });
        writeFileSync(join(this.out, file), Buffer.from(image.data, "base64"));
    }

    jobs(states) {
        const jobs = [];
        for (const [index, state] of states.entries()) {
            jobs.push({ state, sizeName: "1080p", scene: "bright" });
            if (!state.closed) {
                jobs.push({ state, sizeName: "1080p", scene: "dark" });
            }
            const sizes = state.sizes || (index === 0 ? this.scenario.sizes || ["720p", "1440p", "4k", "ultrawide"] : []);
            for (const sizeName of sizes) {
                jobs.push({ state, sizeName, scene: "bright" });
            }
        }
        return jobs.map((job, order) => ({ ...job, order }));
    }

    async run() {
        if (!this.root || !this.scenarioPath || !existsSync(this.root) || !existsSync(this.scenarioPath)) {
            console.log("usage: node ui-shot.mjs <html folder> --scenario <file.json> [--out <folder>] [--only <state>] [--chrome <path>]");
            process.exitCode = 2;
            return;
        }
        this.scenario = JSON.parse(readFileSync(this.scenarioPath, "utf8"));
        const states = (this.scenario.states || [{ name: "open" }]).filter((state) => !this.only || state.name === this.only);
        if (states.length === 0) {
            console.log(`no state named ${this.only} in the scenario`);
            process.exitCode = 2;
            return;
        }
        mkdirSync(this.out, { recursive: true });
        await this.serve();
        try {
            await this.launch();
            const jobs = this.jobs(states);
            const tabs = await Promise.all(Array.from({ length: Math.min(4, jobs.length) }, () => this.tab()));
            await Promise.all(tabs.map(async (tab) => {
                while (jobs.length > 0) {
                    await tab.capture(jobs.shift());
                }
            }));
            this.shots.sort((a, b) => a.order - b.order);
            await tabs[0].sheets();
        } finally {
            this.server.close();
            this.server.closeAllConnections();
            await this.quit();
        }
        this.report();
    }

    report() {
        const order = ["error", "warn", "info"];
        const findings = this.findings.map(({ key, ...item }) => item).sort((a, b) => order.indexOf(a.severity) - order.indexOf(b.severity));
        writeFileSync(join(this.out, "report.json"), JSON.stringify({ shots: this.shots, findings, metrics: this.metrics }, null, 4));
        for (const item of findings) {
            const more = item.where.length > 1 ? ` (+${item.where.length - 1} more)` : "";
            console.log(`[${item.severity}] ${item.rule} ${item.message} - ${item.where[0]}${more}`);
        }
        const count = (severity) => findings.filter((item) => item.severity === severity).length;
        console.log(`UI_SHOT shots=${this.shots.length} error=${count("error")} warn=${count("warn")} info=${count("info")} sheet=${join(this.out, "sheet.png")}`);
        process.exitCode = count("error") > 0 ? 1 : 0;
    }
}

new UiShot(process.argv.slice(2)).run().catch((error) => {
    console.log(`UI_SHOT failed: ${error.message}`);
    process.exitCode = 3;
});
