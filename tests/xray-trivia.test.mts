import assert from "node:assert/strict";
import { test } from "node:test";
import { generate } from "../addons/org.ersatzrs.addon.xray-trivia/libexec/service.mts";
import {
  parseInput,
  type Request,
} from "../addons/org.ersatzrs.addon.xray-trivia/libexec/guide.mts";

const start = "2026-11-01T14:00:00Z", stop = "2026-11-01T15:00:00Z";
const boundary = "2026-11-01T14:30:00.000000200Z";
const identity = { playout_id: 4, first_item_id: 9 };
const segments = [
  {
    item_id: 9,
    media_item_id: 5,
    start,
    finish: boundary,
    in_point_milliseconds: 0,
    out_point_milliseconds: 1800000,
  },
  {
    item_id: 10,
    media_item_id: 6,
    start: boundary,
    finish: stop,
    in_point_milliseconds: 0,
    out_point_milliseconds: 1800000,
  },
];
const programme = {
  identity,
  title: "Feature",
  sub_title: null,
  custom_title: null,
  description: null,
  start,
  stop,
  segments,
};
const channel = {
  id: 3,
  number: "3",
  name: "Cinema",
  programmes: [programme],
  context: {
    current: identity,
    next: null,
    continuing: null,
    ambiguous: false,
    later_today: [],
  },
};
const request = {
  schema_version: 3,
  generation: "synthetic",
  locale: "nl",
  timezone: "Europe/Amsterdam",
  window: { start, finish: stop },
  captured_at: start,
  channels: [channel],
};
const item = {
  imdbId: "tt0000005",
  cast: [{ name: "Actor", role: "Pilot" }],
  trivia: [
    { text: "Safe fact", isSpoiler: false },
    { text: "Secret".padEnd(1000, "!"), isSpoiler: true },
    { text: "Unclassified" },
  ],
};

function output(r: Request, id = "5") {
  return generate(r, r.channels[0], { mediaId: id, item }).service;
}

test("emits both fixed pages with closed navigation and correct locale", () => {
  const service = output(request);
  assert.deepEqual(
    new Set(service.pages.map((p) => p.address.page)),
    new Set([230, 231]),
  );
  const targets = new Set(service.pages.map((p) => JSON.stringify(p.address)));
  assert.ok(
    service.pages.every((p) =>
      p.navigation.every((n) => targets.has(JSON.stringify(n.target)))
    ),
  );
  assert.equal(service.language, "nld");
  assert.match(JSON.stringify(service), /Pilot/);
  assert.equal(output({ ...request, locale: "en-US" }).language, "eng");
});

test("spoilers including unknown spoiler status are concealed on every continuation", () => {
  const pages = output(request).pages.filter((p) => p.address.page === 231);
  assert.ok(pages.length > 1);
  for (const page of pages) {
    const runs = page.rows.flatMap((row) => row.runs);
    const visible = runs.filter((r) => !r.style.conceal).map((r) =>
      r.content.text
    ).join(" ");
    assert.doesNotMatch(visible, /Secret|Unclassified|!{3}/);
    if (runs.some((r) => r.style.conceal)) assert.match(visible, /REVEAL/);
  }
  assert.match(JSON.stringify(pages), /Safe fact/);
});

test("segment gaps and null, ambiguous or stale sources never show old cast", () => {
  const r = structuredClone(request) as Request;
  assert.doesNotMatch(JSON.stringify(output(r, "8")), /Pilot/);
  const base = r.channels[0].programmes[0].segments[0];
  for (const values of [[], [base, base], [{ ...base, media_item_id: null }]]) {
    r.channels[0].programmes[0].segments = values;
    assert.doesNotMatch(JSON.stringify(output(r)), /Pilot|Unclassified/);
  }
});

test("honors nanosecond boundaries and exact int64 identifiers", () => {
  const before = { ...request, captured_at: "2026-11-01T14:30:00.000000199Z" };
  assert.match(JSON.stringify(output(before)), /Pilot/);
  assert.doesNotMatch(
    JSON.stringify(output({ ...request, captured_at: boundary })),
    /Pilot/,
  );
  const big = parseInput(
    JSON.stringify(request).replace(
      '"media_item_id":5',
      '"media_item_id":9007199254740993',
    ),
  );
  assert.match(JSON.stringify(output(big, "9007199254740993")), /Pilot/);
  assert.doesNotMatch(JSON.stringify(output(big, "9007199254740992")), /Pilot/);
});
