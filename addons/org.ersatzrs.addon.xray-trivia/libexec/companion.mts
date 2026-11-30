import { displayText, wrap } from "./display-text.mts";
export type Art = [number, number, string, string | number[], boolean?];
import type { Programme } from "./guide.mts";

export const XRAY = 230, TRIVIA = 231;
type Credit = { name: string; role?: string; isSpoiler?: boolean };
type Fact = { text: string; isSpoiler?: boolean };
export type Item = {
  imdbId?: string;
  castSource?: string;
  cast?: Credit[];
  trivia?: Fact[];
};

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

export function companionCards(
  channelName: string,
  programme: Programme | undefined,
  item: Item | undefined,
  language: string,
  clock: Intl.DateTimeFormat,
): Sheet[] {
  const nl = language === "nld";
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
      parts.splice(0, parts.length, [{
        text: nl
          ? "Bron past niet op deze pagina."
          : "Source exceeds page capacity.",
        colour: "white",
      }]);
    }
    const xray = page === XRAY;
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
        [3, 2, "white", short(channelName, 35)],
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
        [24, 31, "cyan", String(XRAY)],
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
    XRAY,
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
    TRIVIA,
    trivia,
    facts.length ? "IMDb / " + item!.imdbId : "IMDb trivia",
  );
  return result;
}
