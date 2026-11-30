import { argv, env, exit, stdin } from "node:process";
import { currentItem, parseInput, type Request } from "./guide.mts";
import { generate } from "./service.mts";
import { readCurrentSidecar } from "./sidecar.mts";

function selectChannel(request: Request, id: string | undefined) {
  if (
    request.schema_version !== 3 || !Array.isArray(request.channels) ||
    !request.channels.length || request.channels.length > 256
  ) {
    throw new Error("A v3 request with guide channels is required");
  }
  const matches = id
    ? request.channels.filter((c) => String(c.id) === id)
    : request.channels;
  if (matches.length !== 1) {
    throw new Error("Select the output channel in the add-on profile");
  }
  return matches[0];
}

async function request() {
  const chunks: Uint8Array[] = [];
  let length = 0;
  for await (const chunk of stdin) {
    length += chunk.byteLength;
    if (length > 4 * 1024 * 1024) throw new Error("Request exceeds size limit");
    chunks.push(chunk);
  }
  const bytes = new Uint8Array(length);
  let offset = 0;
  for (const chunk of chunks) {
    bytes.set(chunk, offset);
    offset += chunk.byteLength;
  }
  return parseInput(
    new TextDecoder("utf-8", { fatal: true }).decode(bytes),
  ) as Request;
}

if (import.meta.main) {
  try {
    const op = argv[2];
    const selected = env.ERSATZRS_ADDON_SETTING_CHANNEL_ID;
    if (
      selected &&
      (!/^[1-9]\d{0,18}$/.test(selected) ||
        BigInt(selected) > 9223372036854775807n)
    ) {
      throw new Error("Invalid channel ID");
    }
    if (op === "check") {
      console.log(
        JSON.stringify({
          status: "ready",
          code: "ready",
          message: "X-Ray and IMDb trivia producer is available.",
        }),
      );
    } else if (op === "pages") {
      const guide = await request();
      const channel = selectChannel(guide, selected);
      const { mediaId } = currentItem(channel, guide.captured_at);
      const source = mediaId
        ? await readCurrentSidecar(env.ERSATZRS_ADDON_DATA_DIR, mediaId)
        : undefined;
      const output = JSON.stringify(generate(guide, channel, source));
      if (new TextEncoder().encode(output).length > 8 * 1024 * 1024) {
        throw new Error("Output exceeds size limit");
      }
      console.log(output);
    } else throw new Error("Unsupported operation");
  } catch {
    console.error(
      JSON.stringify({
        code: "invalid-xray-request",
        message: "Check the v3 guide input and the selected channel ID.",
      }),
    );
    exit(65);
  }
}
