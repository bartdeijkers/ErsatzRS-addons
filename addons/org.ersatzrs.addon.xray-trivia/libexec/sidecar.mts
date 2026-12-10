import { constants } from "node:fs";
import { open } from "node:fs/promises";
import { isAbsolute, join } from "node:path";
import { isDeepStrictEqual } from "node:util";
import type { Item } from "./companion.mts";

function record(value: unknown): value is Record<string, unknown> {
  return !!value && typeof value === "object" && !Array.isArray(value);
}
function string(value: unknown, max: number): value is string {
  return typeof value === "string" && value.trim().length > 0 &&
    value.length <= max;
}
function optionalText(v: unknown, max: number) {
  return v === undefined || typeof v === "string" && v.length <= max;
}
function positiveId(id: string) {
  return /^[1-9]\d{0,18}$/.test(id) && BigInt(id) <= 9223372036854775807n;
}

async function readJson(path: string, limit: number): Promise<unknown> {
  let file;
  try {
    file = await open(path, constants.O_RDONLY | (constants.O_NONBLOCK ?? 0));
  } catch (error) {
    if (
      (error as NodeJS.ErrnoException).code === "ENOENT" ||
      (error as NodeJS.ErrnoException).code === "ENOTDIR"
    ) return undefined;
    throw error;
  }
  try {
    const st = await file.stat();
    if (!st.isFile() || st.size <= 0 || st.size > limit) {
      throw new Error("Invalid sidecar size or file type");
    }
    const bytes = new Uint8Array(st.size + 1);
    let n = 0;
    while (n < bytes.length) {
      const { bytesRead } = await file.read(bytes, n, bytes.length - n);
      if (!bytesRead) break;
      n += bytesRead;
    }
    if (n !== st.size) throw new Error("Sidecar changed during read");
    return JSON.parse(
      new TextDecoder("utf-8", { fatal: true }).decode(bytes.subarray(0, n)),
    );
  } finally {
    await file.close();
  }
}

function sidecar(value: unknown): Item {
  if (
    !record(value) || value.schema_version !== 1 ||
    !optionalText(value.castSource, 100) ||
    value.imdbId !== undefined &&
      (typeof value.imdbId !== "string" || !/^tt\d{7,12}$/.test(value.imdbId))
  ) {
    throw new Error("Invalid sidecar metadata");
  }
  const cast = value.cast ?? [], trivia = value.trivia ?? [];
  if (
    !Array.isArray(cast) || cast.length > 60 || !Array.isArray(trivia) ||
    trivia.length > 10
  ) throw new Error("Invalid sidecar rows");
  if (trivia.length && !value.imdbId) {
    throw new Error("IMDb trivia requires the exact IMDb title");
  }
  const credits = cast.map((c) => {
    if (
      !record(c) || !string(c.name, 120) || !optionalText(c.role, 160) ||
      c.isSpoiler !== undefined && typeof c.isSpoiler !== "boolean"
    ) throw new Error("Invalid credit");
    return {
      name: c.name,
      role: c.role as string | undefined,
      isSpoiler: c.isSpoiler === true,
    };
  });
  const facts = trivia.flatMap((t) => {
    if (!record(t) || !string(t.text, 1600)) throw new Error("Invalid trivia");
    const titleUrl = "https://www.imdb.com/title/" + value.imdbId + "/";
    if (typeof t.source !== "string" || !t.source.startsWith(titleUrl)) {
      return [];
    }
    return [{ text: t.text, isSpoiler: t.isSpoiler !== false }];
  });
  return {
    castSource: value.castSource as string | undefined,
    imdbId: value.imdbId as string | undefined,
    cast: credits,
    trivia: facts,
  };
}

async function indexedPaths(
  dataDir: string | undefined,
  mediaId: string,
): Promise<unknown[]> {
  if (!dataDir || !isAbsolute(dataDir)) return [];
  const index = await readJson(
    join(dataDir, "sidecar-index", mediaId + ".json"),
    64 * 1024,
  );
  return record(index) && index.schema_version === 1 &&
      Array.isArray(index.paths)
    ? index.paths
    : [];
}

export async function readCurrentSidecar(
  dataDir: string | undefined,
  mediaId: string,
  suppliedPaths?: string[],
) {
  if (!positiveId(mediaId)) return undefined;
  try {
    const paths = suppliedPaths ?? await indexedPaths(dataDir, mediaId);
    if (!Array.isArray(paths) || paths.length > 128) return undefined;
    let item: Item | undefined;
    for (const path of new Set(paths)) {
      if (
        !string(path, 4096) || !isAbsolute(path) ||
        !path.toLowerCase().endsWith(".xray.json") || path.includes("\u0000")
      ) return undefined;
      const value = await readJson(path, 128 * 1024);
      if (value === undefined) continue;
      const candidate = sidecar(value);
      if (item && !isDeepStrictEqual(item, candidate)) return undefined;
      item = candidate;
    }
    return item ? { mediaId, item } : undefined;
  } catch {
    // The content source is optional. The schedule and both navigation targets remain usable.
    return undefined;
  }
}
