import fs from "node:fs";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { Browser } from "../../scripts/browser.mjs";
import { KINDS } from "./blocks.mjs";
const KIT = path.dirname(fileURLToPath(import.meta.url)).replaceAll("\\", "/") + "/";
const url = (f) => pathToFileURL(path.resolve(f)).href;
const stamp = () => (new Date()).toLocaleTimeString("en-GB");
function clock(dir, text) {
    const line = `${stamp()} ${text}`;
    fs.appendFileSync(path.join(dir, "clock.txt"), line + "\n");
    console.log(line);
}
function readSpec(file) {
    if (!file || !fs.existsSync(file)) throw new Error("use: node <script> <spec.json>; examples: " + KIT + "example-prop.json, example-ui.json");
    const spec = JSON.parse(fs.readFileSync(file, "utf8"));
    spec.dir = path.dirname(path.resolve(file)).replaceAll("\\", "/");
    spec.file = path.resolve(file).replaceAll("\\", "/");
    spec.size ||= "16:9";
    spec.second ??= KINDS[spec.kind]?.second;
    const bad = [];
    for (const k of ["title", "say"]) if (!spec[k]) bad.push(`"${k}" is missing`);
    if (!Array.isArray(spec.designs) || spec.designs.length < 2 || spec.designs.length > 6) bad.push('"designs" needs 2 to 6 entries');
    spec.designs?.forEach((d, i) => {
        for (const k of ["name", "line"]) if (!d[k]) bad.push(`design ${i + 1}: "${k}" is missing`);
    });
    if (!(spec.pick >= 1 && spec.pick <= spec.designs?.length)) bad.push('"pick" is the number we recommend');
    if (bad.length) throw new Error("spec refused:\n- " + bad.join("\n- "));
    spec.designs.forEach((d, i) => {
        d.id = i + 1;
        d.dir = `${spec.dir}/paint/${i + 1}`;
    });
    return spec;
}
const browser = () => Browser.open(["--allow-file-access-from-files"]);
const isMain = (url2) => Boolean(process.argv[1]) && path.resolve(process.argv[1]) === fileURLToPath(url2);
const FONT = `@font-face{font-family:Board;src:local('Noto Sans Thai'),local('Noto Sans'),local('Leelawadee UI'),local('Segoe UI'),local('Arial')}`;
export {
    FONT,
    KIT,
    browser,
    clock,
    isMain,
    readSpec,
    stamp,
    url
};
