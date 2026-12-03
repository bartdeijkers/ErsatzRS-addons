import { displayText, wrap } from "./display-text.mts";
import type { Art } from "./edition.mts";
import type { Channel } from "./pages.mts";

export type CompanionLayout = { xray: number; trivia: number };
type Credit = { name: string; role?: string; isSpoiler?: boolean };
type Fact = { text: string; isSpoiler?: boolean };
type Item = {
  imdbId?: string;
  castSource?: string;
  cast?: Credit[];
  trivia?: Fact[];
};
export type ItemCatalogue = Record<string, Item>;
type Line = { text: string; colour: string; concealed?: boolean };
type Sheet = { page: number; part: number; art: Art[] };

function printable(value: unknown) {
  return typeof value === "string" ? displayText(value).trim() : "";
}

function linesOf(value: string, width = 35): string[] {
  return wrap(printable(value), width);
}

function short(value: string, width: number) {
  const letters = Array.from(printable(value));
  return letters.length > width
    ? letters.slice(0, width - 3).join("") + "..."
    : letters.join("");
}

function currentItem(
  channel: Channel,
  captured: number,
  catalogue: ItemCatalogue,
) {
  const id = channel.context.current;
  if (!id) return {};
  const programmes = channel.programmes.filter((p) =>
    p.identity.playout_id === id.playout_id &&
    p.identity.first_item_id === id.first_item_id &&
    Date.parse(p.start) <= captured && captured < Date.parse(p.stop)
  );
  if (programmes.length !== 1) return {};
  const programme = programmes[0];
  const segments = programme.segments as {
    start: string;
    finish: string;
    media_item_id: number | bigint | null;
  }[];
  const active = segments.filter((s) =>
    Date.parse(s.start) <= captured && captured < Date.parse(s.finish)
  );
  if (active.length !== 1 || active[0].media_item_id == null) return {};
  const key = String(active[0].media_item_id);
  return {
    programme,
    item: Object.hasOwn(catalogue, key) ? catalogue[key] : undefined,
  };
}

export function companionCards(
  channel: Channel,
  captured: number,
  layout: CompanionLayout,
  catalogue: ItemCatalogue,
  language: string,
  index: number,
  clock: Intl.DateTimeFormat,
): Sheet[] {
  const nl = language === "nld";
  const { programme, item } = currentItem(channel, captured, catalogue);
  const title = programme
    ? programme.sub_title || programme.custom_title || programme.title
    : "";
  const slot = programme
    ? clock.format(new Date(programme.start)) + " - " +
      clock.format(new Date(programme.stop))
    : "";
  const reveal = nl ? "Spoiler: druk op REVEAL" : "Spoiler: press REVEAL";
  const noItem = nl
    ? "Geen actief programma gevonden."
    : "No programme is on air.";
  const result: Sheet[] = [];

  function emit(page: number, blocks: Line[][], source: string) {
    const parts: Line[][] = [[]];
    for (const block of blocks) {
      let body = parts[parts.length - 1];
      if (body.length && body.length + 1 + block.length > 11) {
        body = [];
        parts.push(body);
      } else if (body.length) body.push({ text: "", colour: "white" });
      for (const line of block) {
        if (body.length === 11) {
          body = [];
          parts.push(body);
          if (line.concealed) body.push({ text: reveal, colour: "yellow" });
        }
        body.push(line);
      }
    }
    if (parts.length > 64) {
      throw new Error("Companion page exceeds the subpage limit");
    }
    const xray = page === layout.xray;
    const header = xray ? "X-RAY" : "IMDb TRIVIA";
    const partner = xray ? "TRIVIA" : "X-RAY";
    const tint = xray ? "cyan" : "yellow";
    parts.forEach((body, part) => {
      const art: Art[] = [
        [1, 2, tint, header],
        [1, 28, "white", (part + 1) + " / " + parts.length],
        [2, 2, tint, [
          63,
          12,
          63,
          12,
          63,
          12,
          63,
          12,
          63,
          12,
          63,
          12,
          63,
          12,
          63,
          12,
        ]],
        [3, 2, "white", short(channel.name, 35)],
        [
          8,
          2,
          tint,
          xray
            ? (nl ? "BEZETTING" : "CAST")
            : (nl ? "ACHTER DE SCHERMEN" : "BEHIND THE SCENES"),
        ],
        [23, 2, "white", short(source, 35)],
        [24, 2, "red", nl ? "VORIGE" : "PREV"],
        [24, 11, "green", nl ? "VOLGENDE" : "NEXT"],
        [24, 22, "yellow", partner],
        [24, 31, "cyan", String(index)],
      ];
      const heading = linesOf(title);
      heading.slice(0, 2).forEach((line, i) =>
        art.push([
          4 + i,
          2,
          "yellow",
          i === 1 && heading.length > 2
            ? short(heading.slice(1).join(" "), 35)
            : line,
        ])
      );
      if (slot) art.push([6, 2, "white", slot]);
      body.forEach((line, i) => {
        if (line.text) {
          art.push([10 + i, 3, line.colour, line.text, line.concealed]);
        }
      });
      result.push({ page, part, art });
    });
  }

  const credits = (item?.cast ?? []).filter((c) => printable(c.name));
  const cast = credits.map((c) => {
    const concealed = c.isSpoiler === true;
    const block: Line[] = concealed ? [{ text: reveal, colour: "yellow" }] : [];
    for (const name of linesOf(c.name)) {
      block.push({ text: name, colour: "cyan", concealed });
    }
    for (const role of linesOf(c.role ?? "")) {
      block.push({ text: role, colour: "white", concealed });
    }
    return block;
  });
  if (!cast.length) {
    cast.push([{
      text: !programme
        ? noItem
        : nl
        ? "Geen castgegevens voor deze titel."
        : "No cast credits for this title.",
      colour: "white",
    }]);
  }
  const local = nl ? "Mediabibliotheek" : "Media library";
  emit(
    layout.xray,
    cast,
    credits.length
      ? (nl ? "Bron: " : "Source: ") + (printable(item?.castSource) || local)
      : "X-Ray",
  );

  const imdb = /^tt[0-9]{7,12}$/.test(item?.imdbId ?? "");
  const facts = (imdb ? item?.trivia ?? [] : []).filter((fact) =>
    printable(fact.text)
  );
  const trivia = facts.map((fact) => {
    const concealed = fact.isSpoiler !== false;
    const block: Line[] = concealed ? [{ text: reveal, colour: "yellow" }] : [];
    for (const text of linesOf(fact.text)) {
      block.push({ text, colour: "white", concealed });
    }
    return block;
  });
  if (!trivia.length) {
    trivia.push([{
      text: !programme
        ? noItem
        : nl
        ? "Geen IMDb-trivia voor deze titel."
        : "No IMDb trivia for this title.",
      colour: "white",
    }]);
  }
  emit(
    layout.trivia,
    trivia,
    facts.length ? "IMDb / " + item!.imdbId : "IMDb trivia",
  );
  return result;
}
