#!/usr/bin/env node
import { readFileSync, readdirSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

class UiSearch {
    constructor(argv) {
        this.args = argv;
        this.folder = join(dirname(fileURLToPath(import.meta.url)), "..", "assets", "ui-ux-pro-max");
        this.domain = this.option("--domain", "");
        this.stack = this.option("--stack", "");
        this.count = Math.max(1, Number(this.option("-n", "3")) || 3);
        this.query = argv.filter((arg, index) => !arg.startsWith("-") && !["--domain", "--stack", "-n"].includes(argv[index - 1])).join(" ");
        this.domains = {
            style: { file: "styles", title: "Style Category", search: ["Style Category", "Keywords", "Best For", "Aliases"], hide: ["Style ID", "Aliases", "Keywords"] },
            color: { file: "colors", title: "Product Type", search: ["Product Type", "Notes"], hide: [] },
            type: { file: "typography", title: "Font Pairing Name", search: ["Font Pairing Name", "Category", "Mood/Style Keywords", "Best For"], hide: ["Mood/Style Keywords"] },
            ux: { file: "ux-guidelines", title: "Issue", search: ["Category", "Issue", "Description", "Do", "Don't"], hide: [] },
            product: { file: "products", title: "Product Type", search: ["Product Type", "Keywords"], hide: ["Keywords"] },
            reasoning: { file: "ui-reasoning", title: "UI_Category", search: ["UI_Category"], hide: [] },
            landing: { file: "landing", title: "Pattern Name", search: ["Pattern Name", "Keywords", "Aliases"], hide: ["No", "Keywords", "Pattern ID", "Aliases"] },
            icon: { file: "icons", title: "Icon Name", search: ["Icon Name", "Category", "Keywords", "Best For"], hide: ["No", "Keywords"] },
            gsap: { file: "motion", title: "Category", search: ["Category", "Keywords", "Trigger"], hide: ["No", "Keywords"] },
            app: { file: "app-interface", title: "Issue", search: ["Issue", "Category", "Keywords", "Description"], hide: ["No", "Keywords"] },
            react: { file: "react-performance", title: "Issue", search: ["Issue", "Category", "Keywords", "Description"], hide: ["No", "Keywords"] },
            font: { file: "fonts", title: "Family", search: ["Family", "Category", "Keywords", "Subsets"], hide: [] },
            platform: { file: "styles-platform", title: "Style Category", search: ["Style Category", "Keywords", "Best For", "Aliases"], hide: ["Style ID", "Aliases", "Keywords"] },
            "ux-platform": { file: "ux-platform", title: "Issue", search: ["Issue", "Category", "Platform", "Description"], hide: [] },
            chart: { file: "charts", title: "Data Type", search: ["Data Type", "Keywords", "When to Use"], hide: ["Keywords"] },
        };
    }

    option(flag, fallback) {
        const index = this.args.indexOf(flag);
        return index >= 0 && this.args[index + 1] ? this.args[index + 1] : fallback;
    }

    table(name) {
        const text = readFileSync(join(this.folder, `${name}.csv`), "utf8").replace(/^\ufeff/, "").replace(/\r\n/g, "\n");
        const rows = [];
        let row = [];
        let cell = "";
        let quoted = false;
        for (let at = 0; at < text.length; at++) {
            const mark = text[at];
            if (quoted) {
                if (mark === '"' && text[at + 1] === '"') {
                    cell += '"';
                    at++;
                } else if (mark === '"') {
                    quoted = false;
                } else {
                    cell += mark;
                }
            } else if (mark === '"') {
                quoted = true;
            } else if (mark === "," || mark === "\n") {
                row.push(cell);
                cell = "";
                if (mark === "\n") {
                    rows.push(row);
                    row = [];
                }
            } else {
                cell += mark;
            }
        }
        if (cell || row.length > 0) {
            rows.push([...row, cell]);
        }
        const head = rows.shift();
        return rows.map((cells) => Object.fromEntries(head.map((key, index) => [key, cells[index] || ""])));
    }

    words(text) {
        return (text.toLowerCase().match(/[a-z0-9]+|[\u0e00-\u0e7f]+/g) || []).filter((word) => word.length > 1).map((word) => word.replace(/(?<=[a-z]{3})s$/, ""));
    }

    rank(rows, fields, query) {
        const docs = rows.map((row) => fields.flatMap((field, index) => Array(index === 0 ? 3 : 1).fill(this.words(row[field] || "")).flat()));
        const mean = docs.reduce((sum, doc) => sum + doc.length, 0) / Math.max(1, docs.length);
        const terms = [...new Set(this.words(query))];
        const weight = new Map(terms.map((term) => {
            const hits = docs.filter((doc) => doc.includes(term)).length;
            return [term, Math.log(1 + (docs.length - hits + 0.5) / (hits + 0.5))];
        }));
        return rows.map((row, index) => {
            const doc = docs[index];
            const score = terms.reduce((sum, term) => {
                const count = doc.filter((word) => word === term).length;
                return sum + weight.get(term) * (count * 2.5) / (count + 1.5 * (0.25 + 0.75 * doc.length / mean));
            }, 0);
            return { row, score };
        }).filter((item) => item.score > 0).sort((a, b) => b.score - a.score);
    }

    page() {
        const words = this.query.toLowerCase();
        const own = new Set(this.words(this.query));
        const hits = this.table("fivem-pages").map((row) => ({
            row,
            score: row.Words.split(" ").filter((word) => /[\u0e00-\u0e7f]/.test(word) ? words.includes(word) : own.has(word.replace(/(?<=[a-z]{3})s$/, ""))).join("").length,
        })).filter((hit) => hit.score > 0).sort((a, b) => b.score - a.score);
        return hits.length > 0 ? hits[0].row : null;
    }

    print(name, hits, count) {
        const domain = this.domains[name];
        console.log(`\n## ${name}`);
        if (hits.length === 0) {
            console.log("no match; try other words, English works best");
            return;
        }
        for (const { row } of hits.slice(0, count)) {
            console.log(`\n### ${row[domain.title]}`);
            for (const [key, value] of Object.entries(row)) {
                if (key !== domain.title && value && !domain.hide.includes(key)) {
                    console.log(`- ${key}: ${value.replace(/\s+/g, " ")}`);
                }
            }
        }
    }

    search(name, query) {
        const domain = this.domains[name];
        return this.rank(this.table(domain.file), domain.search, query);
    }

    stacks() {
        return readdirSync(join(this.folder, "stacks")).filter((file) => file.endsWith(".csv")).map((file) => file.slice(0, -4));
    }

    run() {
        if (this.stack && this.query && this.stacks().includes(this.stack)) {
            this.domains.stack = { file: `stacks/${this.stack}`, title: "Guideline", search: ["Guideline", "Category", "Description"], hide: ["No", "Status", "Verified At"] };
            this.print("stack", this.search("stack", this.query), this.count);
            return;
        }
        if (!this.query || this.stack || (this.domain && !this.domains[this.domain])) {
            console.log(`usage: node ui-search.mjs "<page and mood>" [--domain ${Object.keys(this.domains).join("|")}] [--stack ${this.stacks().join("|")}] [-n 3]`);
            process.exitCode = 2;
            return;
        }
        const page = this.page();
        const query = page ? `${this.query} ${page.Search}` : this.query;
        if (page) {
            console.log(`page: ${page.Page} (also searching: ${page.Search})`);
        }
        if (this.domain) {
            this.print(this.domain, this.search(this.domain, query), this.count);
            return;
        }
        const products = this.search("product", query).slice(0, this.count);
        const names = products.map((item) => item.row["Product Type"]);
        const same = (name, title) => this.table(this.domains[name].file).filter((row) => names.includes(row[title])).sort((a, b) => names.indexOf(a[title]) - names.indexOf(b[title])).map((row) => ({ row }));
        const moods = same("reasoning", "UI_Category");
        const wanted = moods.flatMap(({ row }) => row.Style_Priority.split("+").map((name) => name.trim()));
        const named = this.table("styles").filter((row) => wanted.includes(row["Style Category"])).sort((a, b) => wanted.indexOf(a["Style Category"]) - wanted.indexOf(b["Style Category"])).map((row) => ({ row }));
        const mood = moods.map(({ row }) => `${row.Style_Priority} ${row.Typography_Mood}`).join(" ");
        this.print("product", products, this.count);
        this.print("reasoning", moods, this.count);
        const own = this.search("style", this.query).slice(0, 1).filter((hit) => !named.some(({ row }) => row === hit.row));
        this.print("style", named.length > 0 ? [...own, ...named].filter(({ row }, index, list) => list.findIndex((item) => item.row["Style Category"] === row["Style Category"]) === index) : this.search("style", `${query} ${mood}`), this.count);
        this.print("color", same("color", "Product Type"), this.count);
        this.print("type", this.search("type", `${query} ${mood}`), this.count);
        console.log("\nSuggestions made for websites: take the idea, not the page. Decide with references/direction.md; Thai text needs a font with Thai from its list.");
    }
}

new UiSearch(process.argv.slice(2)).run();
