import { Browser } from "../../../scripts/browser.mjs";
import { pathToFileURL } from "node:url";
import fs from "node:fs";
import path from "node:path";
if (!process.argv[2]) {
    console.error("usage: axe-check.mjs <url-or-file.html>...");
    process.exit(2);
}
const axeSrc = fs.readFileSync(Browser.find("axe-core/axe.min.js", "AXE_JS"), "utf8");
const b = await Browser.open();
let bad = 0;
for (const a of process.argv.slice(2)) {
    const p = await b.newPage({ viewport: { width: 1280, height: 800 } });
    await p.goto(/^https?:/.test(a) ? a : pathToFileURL(path.resolve(a)).href, { waitUntil: "load", timeout: 2e4 }).catch((e) => {
        console.log(a + "	not loaded: " + e.message.split("\n")[0]);
        bad++;
    });
    await p.waitForTimeout(800);
    await p.addScriptTag({ content: axeSrc });
    const r = await p.evaluate(() => axe.run(document, { resultTypes: ["violations"] }));
    if (r.violations.length) bad++;
    for (const x of r.violations) console.log(`${a}	${x.impact}	${x.id}	n=${x.nodes.length}	${(x.nodes[0].html || "").slice(0, 80)}`);
    if (!r.violations.length) console.log(`${a}	clean`);
    await p.close();
}
await b.close();
process.exit(bad ? 2 : 0);
