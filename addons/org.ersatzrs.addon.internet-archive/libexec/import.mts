// media-list.import.v1: resumable, paged discovery and per-item enrichment.
//
// Discover pages through the same sources as the one-shot list and emits
// overview stubs; enrich opens one item's metadata document. Every request
// arrives as one JSON document on standard input.

import {
  collectionQuery,
  type Fetcher,
  fetchJson,
  itemMetadata,
  jsonLine,
  type Json,
  parseSource,
  ProviderError,
  searchPage,
  text,
} from "./archive.mts";
import { type Entry, fromItem, fromSearchResult, itemRecord, listRecord } from "./list.mts";

export const RECORD_CAPABILITY = "media-list.list.v6";
const MAX_PAGE_ITEMS = 250;
const MAX_TOTAL_HINT = 10_000;
const encoder = new TextEncoder();

type DiscoverRequest = {
  source_url: string;
  record_capability: string;
  cursor?: string | null;
  limits: { max_items: number; max_output_bytes: number };
};

type EnrichRequest = {
  source_url: string;
  record_capability: string;
  provider_id: string;
  overview_fingerprint: string;
  item: Json;
};

/// The opaque continuation value. `t: "s"` resumes a search page (`p` is its
/// zero-based index, `n` its size, `k` the entries of it already emitted);
/// `t: "o"` resumes an item's programme list at offset `o`. `r` is the next
/// rank either way.
type Cursor =
  | { t: "s"; p: number; n: number; k: number; r: number }
  | { t: "o"; o: number; r: number };

function encodeCursor(cursor: Cursor): string {
  const value = JSON.stringify(cursor);
  if (encoder.encode(value).length > 4_096) {
    throw new ProviderError("cursor-too-large", "The archive.org continuation is too long.");
  }
  return value;
}

function count(value: unknown, minimum = 0): number {
  if (typeof value !== "number" || !Number.isSafeInteger(value) || value < minimum) throw new Error();
  return value;
}

export function decodeCursor(raw: string | null | undefined): Cursor | undefined {
  if (raw === undefined || raw === null) return undefined;
  try {
    const value = JSON.parse(raw) as Json;
    if (value.t === "s") {
      return { t: "s", p: count(value.p), n: count(value.n, 1), k: count(value.k), r: count(value.r) };
    }
    if (value.t === "o") return { t: "o", o: count(value.o), r: count(value.r) };
  } catch {
    // Fall through to the bounded error below.
  }
  throw new ProviderError("invalid-cursor", "The discovery cursor is invalid.", 64);
}

const line = jsonLine;

type Page = { header: Json; list?: Json; items: Json[] };

function render(page: Page): string {
  return [page.header, ...(page.list ? [page.list] : []), ...page.items].map(line).join("");
}

/// Emit entries in order until the item or byte limit is reached. At least
/// one entry is always taken, so a continuation page makes progress.
function take(
  entries: Entry[],
  firstRank: number,
  collection: string | undefined,
  maxItems: number,
  budget: number,
): Json[] {
  const items: Json[] = [];
  let used = 0;
  for (const [index, entry] of entries.slice(0, maxItems).entries()) {
    const record = itemRecord(entry, firstRank + index, collection);
    const size = encoder.encode(line(record)).length;
    if (items.length > 0 && used + size > budget) break;
    items.push(record);
    used += size;
  }
  return items;
}

export async function discover(request: DiscoverRequest, fetcher: Fetcher = fetchJson): Promise<string> {
  if (request.record_capability !== RECORD_CAPABILITY) {
    throw new ProviderError("unsupported-record-capability", "Only media-list.list.v6 records are produced.", 64);
  }
  const maxItems = Math.min(Math.max(Number(request.limits?.max_items) || 1, 1), MAX_PAGE_ITEMS);
  const maxBytes = Math.max(Number(request.limits?.max_output_bytes) || 0, 64 * 1024);
  const cursor = decodeCursor(request.cursor);
  const source = parseSource(request.source_url);
  const first = cursor === undefined;

  // Every page of an item or collection reads its metadata document, so the
  // collection title on each item stays the same across pages.
  let name: string | undefined;
  let list: Json | undefined;
  let query: string | undefined;
  let itemDocument: Json | undefined;
  if (source.kind === "search") {
    query = source.query;
    name = `Internet Archive: ${source.query}`.slice(0, 200);
    if (first) {
      list = listRecord({
        sourceUrl: request.source_url,
        name,
        description: `archive.org search results for "${source.query}".`,
      });
    }
  } else {
    const document = await itemMetadata(source.identifier, fetcher);
    const metadata = (document.metadata ?? {}) as Json;
    if (Object.keys(document).length === 0) {
      throw new ProviderError("item-not-found", "This archive.org item does not exist or was removed.", 65);
    }
    name = text(metadata.title, 200) ?? source.identifier;
    const isCollection = String(metadata.mediatype ?? "") === "collection" && source.file === undefined;
    if (isCollection) {
      query = collectionQuery(source.identifier);
    } else {
      itemDocument = document;
    }
    if (first) {
      list = listRecord({
        sourceUrl: request.source_url,
        name,
        description: text(metadata.description),
        identifier: source.identifier,
      });
    }
    if (cursor?.t === "s" && !isCollection || cursor?.t === "o" && isCollection) {
      throw new ProviderError("invalid-cursor", "The discovery cursor does not match this source.", 64);
    }
  }
  const collection = name;

  if (itemDocument !== undefined) {
    const offset = cursor?.t === "o" ? cursor.o : 0;
    const entries = fromItem(source.kind === "details" ? source.identifier : "", itemDocument,
      source.kind === "details" ? source.file : undefined);
    if (offset > entries.length) throw new ProviderError("invalid-cursor", "The discovery cursor is past the end.", 64);
    const remaining = entries.slice(offset);
    const items = take(remaining, offset, collection, maxItems, maxBytes - 1024 - (list ? encoder.encode(line(list)).length : 0));
    const next = offset + items.length;
    const complete = next >= entries.length;
    return render({
      header: {
        record_type: "page",
        complete,
        ...(complete ? {} : { next_cursor: encodeCursor({ t: "o", o: next, r: next }) }),
        total_hint: Math.min(entries.length, MAX_TOTAL_HINT),
        revision_token: null,
      },
      list,
      items,
    });
  }

  const size = cursor?.t === "s" ? cursor.n : maxItems;
  const pageIndex = cursor?.t === "s" ? cursor.p : 0;
  const skip = cursor?.t === "s" ? cursor.k : 0;
  const rank = cursor?.t === "s" ? cursor.r : 0;
  const page = await searchPage(query!, size, pageIndex, fetcher);
  if (skip > page.items.length) throw new ProviderError("invalid-cursor", "The discovery cursor is past the end.", 64);
  const seen = new Set<string>();
  const entries = page.items.slice(skip).flatMap((result) => {
    const entry = fromSearchResult(result);
    if (!entry || seen.has(entry.providerId)) return [];
    seen.add(entry.providerId);
    return [entry];
  });
  if (first && entries.length === 0) {
    throw new ProviderError("no-video", "The archive.org link contains no video items.", 65);
  }
  const items = take(entries, rank, collection, maxItems, maxBytes - 1024 - (list ? encoder.encode(line(list)).length : 0));
  // Entries skipped as duplicates still advance the position in the page.
  const consumed = items.length === entries.length
    ? page.items.length - skip
    : page.items.slice(skip).findIndex((result) => result.identifier === entries[items.length].providerId);
  const reachable = Math.min(page.total ?? 0, MAX_TOTAL_HINT);
  let next: Cursor | undefined;
  if (skip + consumed < page.items.length) {
    next = { t: "s", p: pageIndex, n: size, k: skip + consumed, r: rank + items.length };
  } else if (page.items.length === size && (pageIndex + 1) * size < reachable) {
    next = { t: "s", p: pageIndex + 1, n: size, k: 0, r: rank + items.length };
  }
  return render({
    header: {
      record_type: "page",
      complete: next === undefined,
      ...(next === undefined ? {} : { next_cursor: encodeCursor(next) }),
      total_hint: page.total !== undefined && page.total <= MAX_TOTAL_HINT ? page.total : null,
      revision_token: null,
    },
    list,
    items,
  });
}

function outcome(kind: string, extra: Json = {}): Json {
  return { record_type: "outcome", outcome: kind, ...extra };
}

function unavailable(request: EnrichRequest, code: "unavailable" | "content_restricted"): string {
  return [
    outcome("unavailable", { code: code.replaceAll("_", "-") }),
    {
      ...request.item,
      availability: "unavailable",
      availability_reason: "not_playable",
      availability_reason_code: code,
    },
  ].map(line).join("");
}

export async function enrich(request: EnrichRequest, fetcher: Fetcher = fetchJson): Promise<string> {
  if (request.record_capability !== RECORD_CAPABILITY) {
    return line(outcome("permanent_failure", { code: "unsupported-record-capability" }));
  }
  const item = request.item ?? {};
  let source;
  try {
    source = parseSource(String(item.source_url ?? ""));
  } catch {
    return line(outcome("permanent_failure", { code: "missing-item-url" }));
  }
  if (source.kind !== "details") return line(outcome("permanent_failure", { code: "missing-item-url" }));
  const rank = typeof item.rank === "number" && Number.isSafeInteger(item.rank) ? item.rank : 0;
  const metadata = (item.metadata ?? {}) as Json;
  const collection = text(metadata.collection, 200);
  try {
    const document = await itemMetadata(source.identifier, fetcher);
    if (Object.keys(document).length === 0) return unavailable(request, "unavailable");
    // An overview stub from a collection or search names the whole item;
    // one from an item link names a single programme.
    const whole = !request.provider_id.includes("/");
    const entries = fromItem(source.identifier, document, source.file, whole);
    const entry = entries.find((candidate) => candidate.providerId === request.provider_id) ??
      (whole && entries.length === 1 ? { ...entries[0], providerId: request.provider_id } : undefined);
    if (!entry) return unavailable(request, "unavailable");
    const record = itemRecord(entry, rank, collection);
    if (entry.availability === "unavailable") {
      return [outcome("unavailable", { code: String(record.availability_reason_code).replaceAll("_", "-") }), record]
        .map(line).join("");
    }
    return [outcome("complete"), record].map(line).join("");
  } catch (error) {
    if (error instanceof ProviderError) {
      if (error.code === "no-video" || error.code === "item-not-found") return unavailable(request, "unavailable");
      if (error.transient) {
        return line(outcome("transient_failure", {
          code: error.code,
          ...(error.retryAfterSeconds === undefined ? {} : { retry_after_seconds: error.retryAfterSeconds }),
        }));
      }
      return line(outcome("permanent_failure", { code: error.code }));
    }
    return line(outcome("permanent_failure", { code: "operation-failed" }));
  }
}

export async function runImport(operation: string, input: string, fetcher: Fetcher = fetchJson): Promise<string> {
  let request: unknown;
  try {
    request = JSON.parse(input);
  } catch {
    throw new ProviderError("invalid-request", "The import request is not valid JSON.", 64);
  }
  if (!request || typeof request !== "object" || Array.isArray(request)) {
    throw new ProviderError("invalid-request", "The import request is not a JSON object.", 64);
  }
  return operation === "discover"
    ? await discover(request as DiscoverRequest, fetcher)
    : await enrich(request as EnrichRequest, fetcher);
}
