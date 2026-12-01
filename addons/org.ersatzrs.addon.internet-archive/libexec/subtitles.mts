// media-list.subtitles.v1: hand ErsatzRS the uploader's own subtitle files.
//
// Only sidecars that someone uploaded to the item qualify. The Archive's own
// speech recognition output (`*.asr.srt`, `*.asr.vtt`, derived from
// `*_asr.json`), files named as automatic captions and captions with
// per-word timings (YouTube's automatic tracks) are never offered, because
// the host contract admits manual tracks only. WebVTT is converted
// to SubRip; every track is rewritten as clean, numbered UTF-8 SRT.

import { createHash } from "node:crypto";
import { realpath, writeFile } from "node:fs/promises";
import { join, resolve, sep } from "node:path";
import {
  ADDON_VERSION,
  type ArchiveFile,
  type BytesFetcher,
  downloadUrl,
  fetchBytes,
  type Fetcher,
  fetchJson,
  itemAvailability,
  itemMetadata,
  jsonLine,
  type Json,
  parseSource,
  type Programme,
  programmes,
  ProviderError,
} from "./archive.mts";

/// Bounded identity the host stores with each item operation context.
export const TOOL_VERSION = `internet-archive-${ADDON_VERSION}`;

export function runtimeInfo(): string {
  return jsonLine({ tool_version: TOOL_VERSION });
}

// ---------------------------------------------------------------------------
// Languages

// [ISO 639-1, other codes (639-2/B, 639-2/T, 639-3), names in English and the
// language itself]. Only these spellings are recognised in file names.
const LANGUAGES: [string, string[], string[]][] = [
  ["ar", ["ara"], ["arabic"]],
  ["bg", ["bul"], ["bulgarian"]],
  ["ca", ["cat"], ["catalan", "catala"]],
  ["cs", ["cze", "ces"], ["czech", "cesky", "cestina"]],
  ["da", ["dan"], ["danish", "dansk"]],
  ["de", ["ger", "deu"], ["german", "deutsch"]],
  ["el", ["gre", "ell"], ["greek"]],
  ["en", ["eng"], ["english"]],
  ["eo", ["epo"], ["esperanto"]],
  ["es", ["spa"], ["spanish", "espanol", "castellano"]],
  ["et", ["est"], ["estonian", "eesti"]],
  ["fa", ["per", "fas"], ["persian", "farsi"]],
  ["fi", ["fin"], ["finnish", "suomi"]],
  ["fr", ["fre", "fra"], ["french", "francais"]],
  ["ga", ["gle"], ["irish", "gaeilge"]],
  ["he", ["heb"], ["hebrew"]],
  ["hi", ["hin"], ["hindi"]],
  ["hr", ["hrv"], ["croatian", "hrvatski"]],
  ["hu", ["hun"], ["hungarian", "magyar"]],
  ["id", ["ind"], ["indonesian"]],
  ["is", ["ice", "isl"], ["icelandic", "islenska"]],
  ["it", ["ita"], ["italian", "italiano"]],
  ["ja", ["jpn"], ["japanese"]],
  ["ko", ["kor"], ["korean"]],
  ["lt", ["lit"], ["lithuanian"]],
  ["lv", ["lav"], ["latvian"]],
  ["ms", ["may", "msa"], ["malay"]],
  ["nl", ["dut", "nld"], ["dutch", "nederlands"]],
  ["no", ["nor", "nob", "nno"], ["norwegian", "norsk"]],
  ["pl", ["pol"], ["polish", "polski"]],
  ["pt", ["por"], ["portuguese", "portugues"]],
  ["ro", ["rum", "ron"], ["romanian", "romana"]],
  ["ru", ["rus"], ["russian"]],
  ["sk", ["slo", "slk"], ["slovak", "slovencina"]],
  ["sl", ["slv"], ["slovenian", "slovene"]],
  ["sr", ["srp"], ["serbian"]],
  ["sv", ["swe"], ["swedish", "svenska"]],
  ["th", ["tha"], ["thai"]],
  ["tr", ["tur"], ["turkish", "turkce"]],
  ["uk", ["ukr"], ["ukrainian"]],
  ["vi", ["vie"], ["vietnamese"]],
  ["yi", ["yid"], ["yiddish"]],
  ["zh", ["chi", "zho"], ["chinese"]],
];

function fold(value: string): string {
  return value.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
}

// Three-letter codes that are also ordinary words in titles ("The_Fin",
// "Ice", "Dan"); outside a `.xxx.srt` suffix they never name a language.
const WORD_CODES = new Set(["ara", "cat", "chi", "dan", "est", "fin", "gre", "hun", "ice", "ind", "lit", "may", "nor", "per", "rum", "slo", "tha"]);

/// The ISO 639-1 key of a code or name, or undefined when unknown. `strict`
/// accepts only names and unambiguous three-letter codes.
function languageKey(token: string, strict = false): string | undefined {
  const value = fold(token);
  if (strict && WORD_CODES.has(value)) return undefined;
  for (const [two, codes, names] of LANGUAGES) {
    if ((!strict && value === two) || codes.includes(value) || names.includes(value)) return two;
  }
  return undefined;
}

/// Language of a subtitle file name, as an ISO 639-1 key.
///
/// `.en.srt`, `.nl-NL.vtt`, `.eng.srt`, `_ENG.srt`, ` English.srt` are
/// recognised. A bare two-letter word is only trusted as the last
/// dot-separated part, so a title ending in "…_it.srt" is not Italian.
/// `videoStem` excludes the video's own name from the search.
export function detectLanguage(fileName: string, videoStem?: string): string | undefined {
  let stem = fileName.replace(/^.*\//, "").replace(/\.[^.]+$/, "");
  if (videoStem && fold(stem).startsWith(fold(videoStem))) {
    stem = stem.slice(videoStem.length);
    if (!stem) return undefined;
  }
  const dotted = stem.split(".");
  const last = dotted[dotted.length - 1];
  if (dotted.length > 1 || videoStem) {
    const tag = /^([A-Za-z]{2,3})(?:[-_][A-Za-z0-9]{2,8})*$/.exec(last);
    if (tag) {
      const key = languageKey(tag[1]);
      if (key) return key;
    }
    const named = languageKey(last, true);
    if (named) return named;
  }
  const tokens = stem.split(/[._\s\-()[\]]+/).filter(Boolean);
  for (const token of tokens.slice(-2).reverse()) {
    const key = languageKey(token, true);
    if (key) return key;
  }
  return undefined;
}

// ---------------------------------------------------------------------------
// Candidates

export type Candidate = {
  name: string;
  format: "srt" | "vtt";
  language: string;
  uploaded: boolean;
  size?: number;
};

const AUTOMATIC = /(^|[._\-\s])(asr|auto|autogen|autogenerated|auto-generated|automatic)([._\-\s]|$)/i;

function isPrivate(file: ArchiveFile): boolean {
  return file.private === true || String(file.private ?? "").toLowerCase() === "true";
}

function isAutomatic(file: ArchiveFile): boolean {
  const stem = file.name.replace(/^.*\//, "").replace(/\.[^.]+$/, "");
  return AUTOMATIC.test(stem) ||
    /_asr\.json$|(^|[._])asr\./i.test(file.original ?? "") ||
    /automatic|speech recognition/i.test(file.format ?? "");
}

function stemOf(name: string): string {
  return name.replace(/^.*\//, "").replace(/\.[^.]+$/, "");
}

/// Manual subtitle files that belong to `programme`. In an item with one
/// video every sidecar belongs to it; otherwise its name must start with the
/// video's own name.
export function candidates(files: unknown, programme: Programme, single: boolean): Candidate[] {
  if (!Array.isArray(files)) return [];
  const videoStem = stemOf(programme.original);
  const result: Candidate[] = [];
  for (const file of files as ArchiveFile[]) {
    if (!file || typeof file.name !== "string") continue;
    const extension = /\.(srt|vtt)$/i.exec(file.name)?.[1]?.toLowerCase() as "srt" | "vtt" | undefined;
    if (!extension || isPrivate(file) || isAutomatic(file)) continue;
    const ownName = fold(stemOf(file.name)).startsWith(fold(videoStem));
    if (!single && !ownName) continue;
    const language = detectLanguage(file.name, ownName ? videoStem : undefined);
    if (!language) continue;
    const size = Number(file.size);
    result.push({
      name: file.name,
      format: extension,
      language,
      uploaded: file.source !== "derivative",
      size: Number.isFinite(size) && size > 0 ? size : undefined,
    });
  }
  // SubRip before WebVTT, uploaded before derived, then by name.
  return result.sort((left, right) =>
    Number(left.format !== "srt") - Number(right.format !== "srt") ||
    Number(!left.uploaded) - Number(!right.uploaded) ||
    left.name.localeCompare(right.name, "en")
  );
}

// ---------------------------------------------------------------------------
// SubRip normalisation

function decode(bytes: Uint8Array): string {
  if (bytes[0] === 0xff && bytes[1] === 0xfe) return new TextDecoder("utf-16le").decode(bytes.subarray(2));
  if (bytes[0] === 0xfe && bytes[1] === 0xff) return new TextDecoder("utf-16be").decode(bytes.subarray(2));
  try {
    return new TextDecoder("utf-8", { fatal: true, ignoreBOM: false }).decode(bytes);
  } catch {
    // Older uploads are commonly Windows-1252 rather than UTF-8.
    return new TextDecoder("windows-1252").decode(bytes);
  }
}

const TIMING = /^\s*((?:\d+:)?\d{1,2}:\d{1,2}[,.]\d{1,3})\s+-->\s+((?:\d+:)?\d{1,2}:\d{1,2}[,.]\d{1,3})(?:\s.*)?$/;

function milliseconds(value: string): number {
  const [clock, fraction] = value.split(/[,.]/);
  const parts = clock.split(":").map(Number);
  while (parts.length < 3) parts.unshift(0);
  const [hours, minutes, seconds] = parts;
  return ((hours * 60 + minutes) * 60 + seconds) * 1000 + Number(fraction.padEnd(3, "0").slice(0, 3));
}

function timestamp(total: number): string {
  const pad = (value: number, width = 2) => String(value).padStart(width, "0");
  const ms = total % 1000;
  const seconds = Math.floor(total / 1000) % 60;
  const minutes = Math.floor(total / 60_000) % 60;
  const hours = Math.floor(total / 3_600_000);
  return `${pad(hours)}:${pad(minutes)}:${pad(seconds)},${pad(ms, 3)}`;
}

const ENTITIES: Record<string, string> = { amp: "&", lt: "<", gt: ">", nbsp: " ", quot: '"', apos: "'", lrm: "", rlm: "" };

function vttText(line: string): string {
  return line
    // Voice, class, language and karaoke timestamp tags; keep i/b/u.
    .replace(/<(?!\/?(?:i|b|u)>)[^>]*>/gi, "")
    .replace(/&(amp|lt|gt|nbsp|quot|apos|lrm|rlm);/g, (_, name: string) => ENTITIES[name]);
}

/// YouTube-style automatic captions carry per-word timestamps
/// (`word<00:00:01.199><c> next</c>`); a manually written track does not.
export function hasWordTimings(text: string): boolean {
  return /<(?:\d+:)?\d{2}:\d{2}\.\d{3}>/.test(text);
}

/// Parse SRT or WebVTT text into clean, sequentially numbered SRT that the
/// host's strict reader accepts, or undefined when no cue survives.
export function toSrt(source: string, format: "srt" | "vtt"): string | undefined {
  const lines = source.replace(/^﻿/, "").replace(/\r\n?/g, "\n").split("\n");
  const cues: { start: number; end: number; text: string[] }[] = [];
  let index = 0;
  if (format === "vtt") {
    // Skip the WEBVTT header block.
    while (index < lines.length && lines[index].trim() !== "") index++;
  }
  while (index < lines.length) {
    while (index < lines.length && lines[index].trim() === "") index++;
    const block: string[] = [];
    while (index < lines.length && lines[index].trim() !== "") block.push(lines[index++]);
    if (block.length === 0) break;
    if (format === "vtt" && /^(NOTE|STYLE|REGION)(\s|$)/.test(block[0])) continue;
    const timingAt = block.findIndex((line) => TIMING.test(line));
    if (timingAt < 0 || timingAt > 1) continue;
    const [, start, end] = TIMING.exec(block[timingAt])!;
    const text = block.slice(timingAt + 1)
      .map((line) => (format === "vtt" ? vttText(line) : line).trim())
      .filter((line) => line !== "" && !line.includes("-->"));
    const from = milliseconds(start);
    const to = milliseconds(end);
    if (text.length === 0 || !(to > from)) continue;
    cues.push({ start: from, end: to, text });
  }
  if (cues.length === 0) return undefined;
  cues.sort((left, right) => left.start - right.start);
  return cues.map((cue, position) =>
    `${position + 1}\n${timestamp(cue.start)} --> ${timestamp(cue.end)}\n${cue.text.join("\n")}\n`
  ).join("\n");
}

// ---------------------------------------------------------------------------
// Operation

type Request = {
  source_url: string;
  provider_id: string;
  context_fingerprint: string;
  tool_version: string;
  requested_languages: string[];
  staging_directory: string;
  maximum_file_bytes: number;
  maximum_staging_bytes: number;
};

function parseRequest(raw: string): Request {
  let request: Json;
  try {
    request = JSON.parse(raw);
  } catch {
    throw new ProviderError("invalid-request", "The subtitle request is not valid JSON.", 64);
  }
  const strings = ["source_url", "provider_id", "context_fingerprint", "tool_version", "staging_directory"];
  const numbers = ["maximum_file_bytes", "maximum_staging_bytes"];
  if (
    !request || typeof request !== "object" ||
    strings.some((key) => typeof request[key] !== "string" || request[key] === "") ||
    numbers.some((key) => !Number.isSafeInteger(request[key]) || (request[key] as number) <= 0) ||
    !Array.isArray(request.requested_languages) ||
    request.requested_languages.some((value) => typeof value !== "string")
  ) {
    throw new ProviderError("invalid-request", "The subtitle request is incomplete.", 64);
  }
  return request as unknown as Request;
}

/// Write the requested manual tracks into the host's staging directory and
/// describe them. No matching track is a successful, empty answer.
export async function subtitles(
  raw: string,
  fetcher: Fetcher = fetchJson,
  bytesFetcher: BytesFetcher = fetchBytes,
): Promise<string> {
  const request = parseRequest(raw);
  const answer = (tracks: Json[]) =>
    jsonLine({
      provider_id: request.provider_id,
      context_fingerprint: request.context_fingerprint,
      tool_version: request.tool_version,
      subtitles: tracks,
    });
  const source = parseSource(request.source_url);
  if (source.kind !== "details") {
    throw new ProviderError("unsupported-url", "Subtitles need an archive.org item link.", 64);
  }
  const document = await itemMetadata(source.identifier, fetcher);
  if (itemAvailability(document).availability === "unavailable") return answer([]);
  const found = programmes(document.files);
  const programme = source.file === undefined
    ? found[0]
    : found.find((candidate) => candidate.original === source.file || candidate.playable === source.file);
  if (!programme) return answer([]);
  const available = candidates(document.files, programme, found.length === 1);

  const staging = await realpath(resolve(request.staging_directory)).catch(() => {
    throw new ProviderError("invalid-request", "The subtitle staging directory is unavailable.", 64);
  });
  const encoder = new TextEncoder();
  const tracks: Json[] = [];
  let total = 0;
  for (const requested of request.requested_languages) {
    const key = languageKey(requested.split("-")[0]);
    if (!key) continue;
    for (const candidate of available.filter((item) => item.language === key)) {
      // Markup, styling and blank cues are dropped, so the source may be
      // somewhat larger than the SRT it becomes.
      const limit = request.maximum_file_bytes * 2;
      if (candidate.size !== undefined && candidate.size > limit) continue;
      const bytes = await bytesFetcher(downloadUrl(source.identifier, candidate.name), limit);
      if (!bytes) continue;
      const text = decode(bytes);
      if (hasWordTimings(text)) continue;
      const srt = toSrt(text, candidate.format);
      if (!srt) continue;
      const content = encoder.encode(srt);
      if (content.length > request.maximum_file_bytes || total + content.length > request.maximum_staging_bytes) {
        continue;
      }
      const language = requested.toLowerCase().split("-")[0];
      const relative = `subtitles.${language}.srt`;
      const target = join(staging, relative);
      if (!target.startsWith(staging + sep)) continue;
      await writeFile(target, content, { flag: "wx" });
      total += content.length;
      tracks.push({
        language: requested,
        format: "srt",
        provenance: "manual",
        timeline: "source",
        relative_path: relative,
        byte_length: content.length,
        sha256: createHash("sha256").update(content).digest("hex"),
      });
      break;
    }
  }
  return answer(tracks);
}
