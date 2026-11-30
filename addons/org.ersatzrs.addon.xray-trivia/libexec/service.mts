import {
  type Art,
  companionCards,
  type Item,
  TRIVIA,
  XRAY,
} from "./companion.mts";
import { type Channel, currentItem, type Request } from "./guide.mts";

function rows(art: Art[]) {
  const values = art.toSorted(([a, x], [b, y]) => a - b || x - y);
  return [...new Set(values.map(([row]) => row))].map((row) => ({
    row,
    runs: values.filter(([y]) => y === row).map((
      [, column, foreground, value, conceal],
    ) => ({
      column,
      style: {
        foreground,
        background: "black",
        height: "normal",
        boxed: false,
        flash: false,
        conceal: conceal === true,
      },
      content: typeof value === "string"
        ? { kind: "text", text: value }
        : { kind: "mosaics", cells: value, separated: false },
    })),
  }));
}

function address(page: number, ordinal = 0) {
  return { page, subcode: Math.floor(ordinal / 10) * 16 + ordinal % 10 };
}

export function generate(
  request: Request,
  channel: Channel,
  source: { mediaId: string; item: Item } | undefined,
) {
  if (
    request.schema_version !== 3 || !request.generation ||
    new TextEncoder().encode(request.generation).length > 1024 ||
    request.channels.length > 256 || !request.channels.includes(channel)
  ) throw new Error("Invalid v3 guide context");
  const current = currentItem(channel, request.captured_at);
  const item = source && source.mediaId === current.mediaId
    ? source.item
    : undefined;
  const nl = /^nl(?:-|$)/i.test(request.locale);
  const language = nl ? "nld" : "eng";
  const clock = new Intl.DateTimeFormat(nl ? "nl-NL" : "en-GB", {
    timeZone: request.timezone,
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
  });
  const sheets = companionCards(
    channel.name,
    current.programme,
    item,
    language,
    clock,
  );
  const pages = sheets.map((sheet) => {
    const count = sheets.filter((s) => s.page === sheet.page).length;
    return {
      address: address(sheet.page, sheet.part),
      rows: rows(sheet.art),
      kind: "full_page",
      language,
      national_option: 0,
      navigation: [
        { role: "index", target: address(XRAY) },
        {
          role: "red",
          target: address(sheet.page, (sheet.part + count - 1) % count),
        },
        {
          role: "green",
          target: address(sheet.page, (sheet.part + 1) % count),
        },
        {
          role: "yellow",
          target: address(sheet.page === XRAY ? TRIVIA : XRAY),
        },
        { role: "cyan", target: address(XRAY) },
      ],
    };
  });
  return {
    schema_version: 3,
    service: {
      schema_version: 2,
      generation: request.generation,
      language,
      initial_page: XRAY,
      pages,
      page_enhancements: [],
      magazines: [],
      objects: [],
      drcs: [],
      mots: [],
      empty_object_pages: [],
      mot_selections: pages.map((p) => ({ display: p.address, mot: null })),
    },
    authoring: {
      schema_version: 1,
      template: { id: "xray-trivia", revision: "1" },
      theme: { id: "classic", overrides: [] },
      pages: pages.map((p) => ({
        page: p.address,
        regions: [{
          id: "body",
          kind: "generated",
          area: "main",
          row: 1,
          column: 0,
          width: 40,
          height: 24,
        }],
        dynamic_fields: [{
          id: "programme",
          region: "body",
          binding: "guide.channel-" + channel.id,
        }],
      })),
    },
  };
}
