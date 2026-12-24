import { existsSync, statSync } from "node:fs";
import { createRequire } from "node:module";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { pathToFileURL } from "node:url";

export class Browser {
    static cache() {
        return resolve(process.env.INFRONTOFX_CACHE || join(tmpdir(), "infrontofx"));
    }

    static find(name, override) {
        const places = [join(Browser.cache(), "node", "x.js"), join(process.cwd(), "x.js")];
        for (const id of [process.env[override], name].filter(Boolean)) {
            for (const place of places) {
                try {
                    return createRequire(pathToFileURL(place)).resolve(id);
                } catch {}
            }
        }
        throw new Error(`${name} not found: node scripts/pipeline.mjs setup`);
    }

    static executable() {
        const roots = [process.env.ProgramFiles, process.env["ProgramFiles(x86)"], process.env.LOCALAPPDATA].filter(Boolean);
        const windows = roots.flatMap((root) => [join(root, "Google", "Chrome", "Application", "chrome.exe"), join(root, "Microsoft", "Edge", "Application", "msedge.exe")]);
        const other = ["/opt/pw-browsers/chromium", "/usr/bin/google-chrome", "/usr/bin/chromium", "/usr/bin/chromium-browser", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"];
        return [process.env.CHROME_PATH, ...windows, ...other].filter(Boolean).find((path) => existsSync(path) && statSync(path).isFile());
    }

    static open(args = []) {
        const { chromium } = createRequire(import.meta.url)(Browser.find("playwright-core", "PLAYWRIGHT_CORE"));
        return chromium.launch({ headless: true, executablePath: Browser.executable(), args });
    }
}
