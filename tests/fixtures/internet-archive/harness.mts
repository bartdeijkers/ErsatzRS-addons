// Offline test harness: runs the add-on's own functions against recorded
// fixture documents. No network access is granted to this process.
import process from "node:process";
import { parseDate, parseRuntime, parseSource, programmes, ProviderError } from "../../../addons/org.ersatzrs.addon.internet-archive/libexec/archive.mts";
import { listing, mediaListRecords, ndjson, remoteStreamRecords } from "../../../addons/org.ersatzrs.addon.internet-archive/libexec/list.mts";
import { discover, enrich } from "../../../addons/org.ersatzrs.addon.internet-archive/libexec/import.mts";
import { ffmpegArguments, planPlayback, seekArgument } from "../../../addons/org.ersatzrs.addon.internet-archive/libexec/play.mts";

// Read stdin asynchronously: a synchronous read of a large piped request can
// fail with EAGAIN under Node.js.
let input = "";
process.stdin.setEncoding("utf8");
for await (const chunk of process.stdin) input += chunk;
const request = JSON.parse(input);
const responses: [string, unknown][] = request.responses ?? [];
const fetched: string[] = [];
const fetcher = async (url: string) => {
  fetched.push(url);
  // The longest key contained in the URL wins, so a later page can be told
  // apart by a key such as "page=2&".
  const match = responses.filter(([key]) => url.includes(key))
    .sort((left, right) => right[0].length - left[0].length)[0];
  if (!match) throw new Error(`unexpected request ${url}`);
  const value = match[1] as Record<string, unknown>;
  if (typeof value.__error === "string") {
    throw new ProviderError(value.__error, "fixture failure", 70, value.retry as number | undefined);
  }
  return value;
};

async function run(): Promise<unknown> {
  switch (request.op) {
    case "source":
      try {
        return parseSource(request.url);
      } catch (error) {
        return { error: (error as { code?: string }).code };
      }
    case "runtime":
      return request.values.map(parseRuntime);
    case "date":
      return request.values.map(parseDate);
    case "programmes":
      return programmes(request.files);
    case "media-list": {
      const list = await listing(request.url, fetcher);
      return { lines: ndjson(mediaListRecords(list)), fetched };
    }
    case "remote-stream": {
      const list = await listing(request.url, fetcher);
      return { lines: ndjson(remoteStreamRecords(list, request.compact ?? false)), fetched };
    }
    case "play": {
      try {
        const plan = await planPlayback(request.url, fetcher);
        return { plan, args: ffmpegArguments(plan, seekArgument(request.seek)) };
      } catch (error) {
        return { error: (error as { code?: string }).code };
      }
    }
    case "discover":
      try {
        return { lines: await discover(request.request, fetcher), fetched };
      } catch (error) {
        return { error: (error as { code?: string }).code, fetched };
      }
    case "enrich":
      return { lines: await enrich(request.request, fetcher), fetched };
    case "seek":
      return request.values.map((value: string) => {
        try {
          return seekArgument(value) ?? null;
        } catch {
          return "invalid";
        }
      });
  }
  throw new Error("unknown op");
}

process.stdout.write(JSON.stringify(await run()));
