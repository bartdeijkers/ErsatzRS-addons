// Level 1 display pages from the public, channel-effective repertoire.
import { stdin } from "node:process";

const perPage = 20;
const maxInput = 4 * 1024 * 1024;
const national = {
  en: ["eng", "No clips available"],
  nl: ["nld", "Geen clips beschikbaar"],
  de: ["deu", "Keine Clips verfuegbar"],
  fr: ["fra", "Aucun clip disponible"],
  it: ["ita", "Nessun videoclip disponibile"],
  pl: ["pol", "Brak dostepnych teledyskow"],
  pt: ["por", "Nenhum clipe disponivel"],
  es: ["spa", "No hay videoclips disponibles"],
};

// Plain G0 letters, digits and punctuation fit the base layer in every receiver.
function display(value) {
  return value.normalize("NFKD").replace(/\p{M}/gu, "")
    .replace(/[‘’]/gu, "'").replace(/[“”]/gu, '"').replace(/[–—]/gu, "-")
    .replace(/[^A-Za-z0-9 .,!?'":();+\/&=-]/gu, " ").replace(/\s+/gu, " ").trim();
}

function row(number, text) {
  return { row: number, runs: [{ column: 1,
    style: { foreground: "white", background: "black", height: "normal",
      boxed: false, flash: false, conceal: false },
    content: { kind: "text", text: text.slice(0, 38) } }] };
}

function firstPage() {
  const value = process.env.ERSATZRS_ADDON_SETTING_PAGE_START ?? "300";
  if (!/^\d{3}$/.test(value) || Number(value) < 100 || Number(value) > 850) {
    throw new Error("Choose a first page between 100 and 850 to allow 50 catalogue pages.");
  }
  return Number(value);
}

async function request() {
  const chunks = [];
  let size = 0;
  for await (const chunk of stdin) {
    size += chunk.length;
    if (size > maxInput) throw new Error("The teletext request exceeds 4 MiB.");
    chunks.push(chunk);
  }
  return JSON.parse(new TextDecoder("utf-8", { fatal: true }).decode(Buffer.concat(chunks)));
}

function produce(input, start) {
  if (input?.schema_version !== 3 || typeof input.generation !== "string" ||
      !input.generation || !Object.hasOwn(input, "jukebox_catalog")) {
    throw new Error("A version 3 host request with a jukebox catalogue is required.");
  }
  const catalog = input.jukebox_catalog;
  if (catalog !== null && (typeof catalog?.title !== "string" ||
      !Array.isArray(catalog.entries) || catalog.entries.length > 999)) {
    throw new Error("Invalid jukebox catalogue.");
  }
  const entries = catalog?.entries ?? [];
  const codes = new Set();
  for (const clip of entries) {
    if (typeof clip?.code !== "string" || !/^\d{3}$/.test(clip.code) || clip.code === "000" ||
        codes.has(clip.code) || typeof clip.title !== "string" || typeof clip.artist !== "string") {
      throw new Error("Invalid jukebox clip or duplicate request code.");
    }
    codes.add(clip.code);
  }
  const [language, empty] = national[String(input.locale).split("-")[0].toLowerCase()] ?? national.en;
  const title = display(catalog?.title || "Jukebox") || "Jukebox";
  const count = Math.max(1, Math.ceil(entries.length / perPage));
  const pages = Array.from({ length: count }, (_, n) => {
    const address = { page: start + n, subcode: 0 };
    const clips = entries.slice(n * perPage, (n + 1) * perPage);
    const rows = [row(1, title)];
    clips.forEach((clip, index) => {
      const song = display(clip.title) || display(clip.artist) || "-";
      const performer = display(clip.artist);
      rows.push(row(3 + index, clip.code + " " + song + (performer ? " - " + performer : "")));
    });
    if (!clips.length) rows.push(row(3, empty));
    const links = [{ role: "index", target: { page: start, subcode: 0 } }];
    const footer = [String(address.page), String(n + 1) + "/" + String(count)];
    for (const [direction, offset, sign] of [["red", -1, "<"], ["green", 1, ">"]]) {
      if (n + offset >= 0 && n + offset < count) {
        const page = start + n + offset;
        links.push({ role: direction, target: { page, subcode: 0 } });
        footer.push(sign + " " + page);
      }
    }
    rows.push(row(24, footer.join("   ")));
    return { address, kind: "full_page", language, national_option: 0, rows, navigation: links };
  });
  return { schema_version: 3, service: { schema_version: 2, generation: input.generation,
    language, initial_page: start, pages, page_enhancements: [], magazines: [], objects: [],
    drcs: [], mots: [], mot_selections: pages.map(({address}) => ({display: address, mot: null})),
    empty_object_pages: [] },
    authoring: { schema_version: 1, template: { id: "jukebox", revision: "1" },
      theme: {id: "base", overrides: []},
      pages: pages.map(({address}) => ({page: address, regions: [
        {id: "catalog", kind: "generated", area: "main", row: 1, column: 1, width: 38, height: 24},
      ], dynamic_fields: []})) } };
}

try {
  const start = firstPage();
  if (process.argv[2] === "check") {
    console.log(JSON.stringify({ status: "ready", code: "ready", message: "Jukebox teletext is ready." }));
  } else if (process.argv[2] === "pages") {
    console.log(JSON.stringify(produce(await request(), start)));
  } else {
    throw new Error("Supported operations are check and pages.");
  }
} catch (error) {
  const message = error instanceof SyntaxError || error instanceof TypeError ?
    "Invalid teletext document." : error.message;
  console.error(JSON.stringify({code: "jukebox-teletext-failed", message}));
  process.exitCode = 65;
}
