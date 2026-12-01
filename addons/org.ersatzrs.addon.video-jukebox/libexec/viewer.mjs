import { argv, env, stdin } from "node:process";

const maxCodes = 999;
const maxInputBytes = 4 * 1024 * 1024;

function setting(key, fallback, limit) {
  const value = env[`ERSATZRS_ADDON_SETTING_${key}`]?.trim() || fallback;
  if (Array.from(value).length > limit || /[\u0000-\u001f\u007f]/u.test(value)) {
    throw new Error(`${key} must be a single line of up to ${limit} characters.`);
  }
  return value;
}

async function readRequest() {
  const chunks = [];
  let size = 0;
  for await (const chunk of stdin) {
    size += chunk.length;
    if (size > maxInputBytes) throw new Error("Catalogue request exceeds 4 MiB.");
    chunks.push(chunk);
  }
  const input = new TextDecoder("utf-8", { fatal: true }).decode(Buffer.concat(chunks));
  // SQLite IDs are signed 64-bit integers. Read the original numeric token
  // before the JavaScript Number conversion can round it to a different ID.
  return JSON.parse(input, (key, value, context) => {
    if (key !== "collection_id" && key !== "media_item_id") return value;
    if (typeof value !== "number" || !/^[1-9]\d{0,18}$/.test(context.source)) {
      throw new Error("A positive numeric collection or media ID is required.");
    }
    const id = BigInt(context.source);
    if (id > 9223372036854775807n) throw new Error("ID exceeds the SQLite range.");
    return id;
  });
}

function reservedCodes(islands = []) {
  if (!Array.isArray(islands) || islands.length > maxCodes) {
    throw new Error("Expected a list of reserved code ranges.");
  }
  const reserved = new Set();
  for (const island of islands) {
    if (!island || typeof island.name !== "string" || !island.name.trim() ||
        !Number.isInteger(island.first) || !Number.isInteger(island.last) ||
        island.first < 1 || island.first > island.last || island.last > maxCodes) {
      throw new Error("A reserved range needs a name and endpoints between 001 and 999.");
    }
    for (let code = island.first; code <= island.last; code++) {
      if (reserved.has(code)) throw new Error("Reserved code ranges overlap.");
      reserved.add(code);
    }
  }
  return reserved;
}

function assignCodes(request) {
  if (typeof request?.collection_id !== "bigint" || !Array.isArray(request.catalog) ||
      !Array.isArray(request.previous) || request.previous.length > maxCodes) {
    throw new Error("Expected a collection, catalogue and previous code assignments.");
  }
  const reserved = reservedCodes(request.islands);
  const catalog = new Set();
  for (const item of request.catalog) {
    if (typeof item?.media_item_id !== "bigint" || catalog.has(item.media_item_id)) {
      throw new Error("Catalogue contains a missing or duplicate media ID.");
    }
    catalog.add(item.media_item_id);
  }

  const previousIds = new Set();
  const previousCodes = new Set();
  const byCode = Array(maxCodes + 1);
  for (const entry of request.previous) {
    if (typeof entry?.code !== "string" || !/^\d{3}$/.test(entry.code) || entry.code === "000" ||
        typeof entry.media_item_id !== "bigint" || previousIds.has(entry.media_item_id) ||
        previousCodes.has(entry.code)) {
      throw new Error("Previous assignments must have unique valid media IDs and codes.");
    }
    previousIds.add(entry.media_item_id);
    previousCodes.add(entry.code);
    if (catalog.has(entry.media_item_id)) {
      byCode[Number(entry.code)] = entry.media_item_id;
    }
  }

  let next = 1;
  for (const id of catalog) {
    if (previousIds.has(id)) continue;
    while (next <= maxCodes && (byCode[next] !== undefined || reserved.has(next))) next++;
    if (next > maxCodes) throw new Error("Too few unreserved codes for the new videos.");
    byCode[next++] = id;
  }
  return byCode.flatMap((id, code) => [{
    code: String(code).padStart(3, "0"),
    media_item_id: JSON.rawJSON(id.toString()),
  }]);
}

try {
  if (typeof JSON.rawJSON !== "function") throw new Error("Node.js 22.18 or newer is required.");
  const title = setting("TITLE", "Video jukebox", 80);
  const prompt = setting("PROMPT", "Enter a three-digit code to request a video.", 160);
  if (argv[2] === "check") {
    console.log(JSON.stringify({ status: "ready", code: "ready", message: "Video jukebox is ready." }));
  } else if (argv[2] === "viewer") {
    const entries = assignCodes(await readRequest());
    console.log(JSON.stringify({ entries, title, prompt }));
  } else {
    throw new Error("Supported operations are check and viewer.");
  }
} catch (error) {
  // Syntax errors may quote input. Emit bounded diagnostics without catalogue data.
  const message = error instanceof SyntaxError || error instanceof TypeError ?
    "Invalid jukebox request." : error.message;
  console.error(JSON.stringify({ code: "invalid-jukebox-request", message }));
  process.exitCode = 65;
}
