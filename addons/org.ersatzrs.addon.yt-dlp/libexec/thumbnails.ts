interface ThumbnailSource {
  thumbnails?: unknown;
  thumbnail?: unknown;
  thumbnail_width?: unknown;
  thumbnail_height?: unknown;
}

interface Thumbnail {
  url: string;
  width?: number;
  height?: number;
}

const encoder = new TextEncoder();

export function safeHttpsUrl(value: unknown): string | undefined {
  if (typeof value !== "string" || encoder.encode(value.trim()).length > 2048) {
    return undefined;
  }
  try {
    const url = new URL(value.trim());
    if (
      url.protocol === "https:" && url.hostname && !url.username &&
      !url.password
    ) {
      return url.href;
    }
  } catch {
    // Invalid provider metadata.
  }
}

function candidate(value: unknown): Thumbnail | undefined {
  if (!value || typeof value !== "object" || !("url" in value)) return;
  const url = safeHttpsUrl(value.url);
  if (!url) return;
  const image: Thumbnail = { url };
  for (const key of ["width", "height"] as const) {
    const size = (value as Record<string, unknown>)[key];
    if (typeof size === "number" && Number.isSafeInteger(size) && size > 0) {
      image[key] = size;
    }
  }
  return image;
}

export function reportedThumbnail(
  entry: ThumbnailSource,
): Thumbnail | undefined {
  const reported = candidate({
    url: entry.thumbnail,
    width: entry.thumbnail_width,
    height: entry.thumbnail_height,
  });
  // The YouTube extractor appends guessed sizes without dimensions.
  // Search from highest preference and retain the first safe URL as a fallback.
  let highest: Thumbnail | undefined;
  if (Array.isArray(entry.thumbnails)) {
    for (let i = entry.thumbnails.length - 1; i >= 0; i--) {
      const image = candidate(entry.thumbnails[i]);
      if (!image) continue;
      highest ??= image;
      if (image.width && image.height) return image;
      if (image.url === reported?.url && reported.width && reported.height) {
        return reported;
      }
    }
  }
  return reported ?? highest;
}

export async function selectThumbnail(
  entry: ThumbnailSource,
  batchDeadline?: AbortSignal,
): Promise<Thumbnail | undefined> {
  const image = reportedThumbnail(entry);
  if (image?.width && image.height) return image;
  if (!image) return;
  const url = new URL(image.url);
  const maxres =
    /^\/vi(?:_webp)?\/([\w-]{11})\/maxresdefault(_live)?\.(?:webp|jpg)$/.exec(
      url.pathname,
    );
  if (url.origin !== "https://i.ytimg.com" || !maxres) return image;

  // Older providers can also put the guessed maxres URL in the scalar field.
  // Never send cookies or follow redirects. Bound all three requests together.
  if (batchDeadline?.aborted) return image;
  const timeout = AbortSignal.timeout(2500);
  const signal = batchDeadline
    ? AbortSignal.any([batchDeadline, timeout])
    : timeout;
  const base = `https://i.ytimg.com/vi/${maxres[1]}/`;
  const suffix = `${maxres[2] ?? ""}.jpg`;
  for (
    const address of [
      image.url,
      base + "sddefault" + suffix,
      base + "hqdefault" + suffix,
    ]
  ) {
    try {
      const response = await fetch(address, {
        method: "HEAD",
        redirect: "manual",
        credentials: "omit",
        signal,
      });
      if (response.ok) return address === image.url ? image : { url: address };
      // Only a missing image justifies a smaller variant. A transient failure
      // leaves the best candidate available for the host's normal download.
      if (response.status !== 404 && response.status !== 410) {
        return { url: address };
      }
    } catch {
      return { url: address };
    }
  }
}

export function artwork(
  image: Thumbnail | undefined,
  role: "thumb" | "fanart",
) {
  return image ? [{ ...image, role }] : [];
}
