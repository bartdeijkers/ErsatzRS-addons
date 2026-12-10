type Id = number | bigint;
type Identity = { playout_id: Id; first_item_id: Id };
export type Programme = {
  identity: Identity;
  start: string;
  stop: string;
  title: string;
  custom_title: string | null;
  sub_title: string | null;
  segments: { start: string; finish: string; media_item_id: Id | null }[];
};
export type Channel = {
  id: Id;
  name: string;
  context: { current: Identity | null };
  programmes: Programme[];
};
export type Request = {
  schema_version: number;
  generation: string;
  locale: string;
  timezone: string;
  captured_at: string;
  channels: Channel[];
  current_sidecars?: { channel_id: Id; media_item_id: Id; paths: string[] };
};

// JSON.parse rounds i64 IDs by default. Recover their original digits before lookup.
export function parseInput(source: string) {
  return JSON.parse(
    source,
    (_key: string, value: unknown, context?: { source: string }) => {
      if (
        typeof value !== "number" || !Number.isInteger(value) ||
        Number.isSafeInteger(value)
      ) return value;
      if (!context || !/^-?\d+$/.test(context.source)) {
        throw new Error(
          "Invalid exact integer",
        );
      }
      const id = BigInt(context.source);
      if (id !== BigInt.asIntN(64, id)) {
        throw new Error(
          "Guide identity outside i64",
        );
      }
      return id;
    },
  );
}

function utcNanos(value: string): bigint {
  const match = /T\d{2}:\d{2}:\d{2}(?:\.(\d{1,9}))?Z$/.exec(value);
  const millis = Date.parse(value);
  if (!match || !Number.isFinite(millis)) {
    throw new Error("Invalid UTC instant");
  }
  return BigInt(millis) * 1000000n +
    BigInt((match[1] ?? "").padEnd(9, "0").slice(3));
}

export function currentItem(channel: Channel, captured: string) {
  const now = utcNanos(captured);
  const current = channel.context.current;
  if (!current) return {};
  const matching = channel.programmes.filter((p) =>
    p.identity.playout_id === current.playout_id &&
    p.identity.first_item_id === current.first_item_id &&
    utcNanos(p.start) <= now && now < utcNanos(p.stop)
  );
  if (matching.length !== 1) return {};
  const programme = matching[0];
  const active = programme.segments.filter((s) =>
    utcNanos(s.start) <= now && now < utcNanos(s.finish)
  );
  if (active.length !== 1 || active[0].media_item_id == null) return {};
  return { programme, mediaId: String(active[0].media_item_id) };
}
