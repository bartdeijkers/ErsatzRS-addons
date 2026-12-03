const replacements = new Map(Object.entries({
  "|": "/",
  "–": "-",
  "‐": "-",
  "‑": "-",
  "−": "-",
  "…": "...",
  "•": "*",
  "€": "EUR",
  "♥": "<3",
  "❤": "<3",
}));
const g2 =
  "·←→¡¢£¥§¤‘“«↑↓°±²³×µ¶÷’”»¼½¾¿—¹®©™♪₠‰ɑ⅛⅜⅝⅞ΩÆÐªĦĲĿŁØŒºÞŦŊŉĸæđðħıĳŀłøœßþŧŋ■";
const accent =
  /^[A-Za-z][\u0300-\u0304\u0306-\u0308\u030a\u030b\u030c\u0327\u0328]$/u;

// Convert only viewer-facing metadata before wrapping. Identifiers, the
// catalogue lookup and persisted guide metadata keep their exact spelling.
export function displayText(value: string): string {
  const clean = value.normalize("NFC").replace(
    /[\s\u0000-\u001f\u007f-\u009f]+/gu,
    " ",
  )
    .replace(
      /[\u00ad\u200b-\u200f\u202a-\u202e\u2060-\u206f\ufe00-\ufe0f\ufeff]/gu,
      "",
    );
  return Array.from(clean, (ch) => {
    const replacement = replacements.get(ch);
    if (replacement !== undefined) return replacement;
    if (
      /^[ -~]$/u.test(ch) || g2.includes(ch) || accent.test(ch.normalize("NFD"))
    ) return ch;
    const plain = ch.normalize("NFKD").replace(/\p{Mark}/gu, "");
    if (/^[ -~]+$/u.test(plain)) return plain.replaceAll("|", "/");
    return "(U+" + ch.codePointAt(0)!.toString(16).toUpperCase() + ")";
  }).join("");
}

export function wrap(value: string, width: number): string[] {
  const result: string[] = [];
  let line = "";
  for (const word of value.split(/\s+/u).filter(Boolean)) {
    if (line && Array.from(line + " " + word).length > width) {
      result.push(line);
      line = "";
    }
    const letters = Array.from(word);
    while (letters.length > width) {
      result.push(letters.splice(0, width).join(""));
    }
    if (letters.length) line += (line ? " " : "") + letters.join("");
  }
  if (line) result.push(line);
  return result;
}
