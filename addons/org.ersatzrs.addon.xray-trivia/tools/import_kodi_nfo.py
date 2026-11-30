"""Preview or explicitly apply Kodi metadata from the selected media file's own NFO."""

import argparse
import json
import os
from pathlib import Path
import re
import stat
import tempfile
import xml.etree.ElementTree as ET


SIDECAR_LIMIT = 128 * 1024
IMDB = re.compile(r"tt[0-9]{7,12}")


class MetadataTree(ET.TreeBuilder):
    def doctype(self, name, pubid, system):
        raise ValueError("NFO document types are unsupported.")


def read_bounded(path, limit):
    if not path.is_file() or path.is_symlink():
        raise ValueError("Choose a regular local metadata file.")
    with path.open("rb") as stream:
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise ValueError("Metadata file exceeds the size limit.")
    return data


def unique_fields(pairs):
    result = {}
    for name, value in pairs:
        if name in result:
            raise ValueError("Duplicate sidecar field.")
        result[name] = value
    return result


def width(text):
    return len(text.encode("utf-16-le")) // 2


def existing_sidecar(raw):
    if raw is None:
        return {"schema_version": 1}
    doc = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique_fields,
                     parse_constant=reject_nonfinite)
    if not isinstance(doc, dict) or type(doc.get("schema_version")) is not int or doc["schema_version"] != 1:
        raise ValueError("Invalid existing sidecar version.")
    if "imdbId" in doc and (not isinstance(doc["imdbId"], str) or not IMDB.fullmatch(doc["imdbId"])):
        raise ValueError("Invalid existing IMDb ID.")
    if "castSource" in doc and (not isinstance(doc["castSource"], str) or width(doc["castSource"]) > 100):
        raise ValueError("Invalid existing cast source.")
    for key, field, limit, size in (("cast", "name", 60, 120), ("trivia", "text", 10, 1600)):
        items = doc.get(key, [])
        if not isinstance(items, list) or len(items) > limit:
            raise ValueError("Invalid existing cast or trivia.")
        for item in items:
            if not isinstance(item, dict) or not isinstance(item.get(field), str) or not item[field].strip() or width(item[field]) > size:
                raise ValueError("Invalid existing credit or fact.")
            if "isSpoiler" in item and type(item["isSpoiler"]) is not bool:
                raise ValueError("Invalid existing spoiler flag.")
            if key == "cast" and "role" in item and (not isinstance(item["role"], str) or width(item["role"]) > 160):
                raise ValueError("Invalid existing role.")
    if doc.get("trivia") and not doc.get("imdbId"):
        raise ValueError("Existing trivia has no IMDb ID.")
    return doc


def reject_nonfinite(_value):
    raise ValueError("Non-finite JSON number.")


def provider_ids(root):
    identifiers = {}
    for node in root.findall("uniqueid"):
        provider = node.get("type", "").strip().lower()
        value = (node.text or "").strip()
        if provider == "themoviedb":
            provider = "tmdb"
        if provider not in ("imdb", "tmdb"):
            continue
        if provider == "imdb" and not IMDB.fullmatch(value) or provider == "tmdb" and not re.fullmatch(r"[1-9][0-9]{0,18}", value):
            raise ValueError("Invalid typed NFO identifier.")
        if identifiers.setdefault(provider, value) != value:
            raise ValueError("Conflicting typed NFO identifiers.")
    return identifiers


def credits(root):
    ordered = []
    for actor in root.findall("actor"):
        name = (actor.findtext("name") or "").strip()
        roles = [(n.text or "").strip() for n in actor.findall("role")] or [""]
        order = (actor.findtext("order") or "").strip()
        if name:
            rank = int(order) if re.fullmatch("[0-9]{1,9}", order) else float("inf")
            ordered.extend((rank, name, role) for role in roles)
    actors = [(name, role) for _, name, role in sorted(ordered, key=lambda x: x[0])]
    if root.tag == "musicvideo":
        represented = {name.casefold() for name, _ in actors}
        for node in root.findall("artist"):
            name = (node.text or "").strip()
            if name and name.casefold() not in represented:
                actors.append((name, ""))
                represented.add(name.casefold())
    result = []
    for name, role in dict.fromkeys(actors):
        if width(name) > 120 or width(role) > 160:
            raise ValueError("NFO credit exceeds the sidecar field limit.")
        result.append({"name": name, **({"role": role} if role else {})})
        if len(result) == 60:
            break
    return result


def check_episode(root, stem):
    if root.tag != "episodedetails":
        return
    markers = list(re.finditer(r"(?i)(?:s(\d{1,3})e(\d{1,4})|(\d{1,3})x(\d{1,4}))", stem))
    if len(markers) > 1 or (markers and re.match(r"(?i)(?:[-_. ]*[ex]\d|-\d{1,3}(?:\D|$))", stem[markers[0].end():])):
        raise ValueError("The filename represents multiple episodes.")
    for i, tag in enumerate(("season", "episode")):
        fields = root.findall(tag)
        if len(fields) > 1:
            raise ValueError("Expected a single episode.")
        if fields and markers:
            value = (fields[0].text or "").strip()
            m = markers[0]
            if not value.isdecimal() or int(value) != int(m.group(1 + i) or m.group(3 + i)):
                raise ValueError("NFO season or episode differs from the filename.")


def import_nfo(media, apply=False):
    if not media.is_file() or media.suffix.lower() in ("", ".nfo", ".json"):
        raise ValueError("Select the existing media file.")
    nfo = media.with_suffix(".nfo")
    output = media.with_suffix(".xray.json")
    root = ET.fromstring(read_bounded(nfo, 4 * 1024 * 1024), parser=ET.XMLParser(target=MetadataTree()))
    if root.tag not in ("movie", "episodedetails", "musicvideo") or any(
        child.tag in ("movie", "episodedetails", "musicvideo") for child in list(root.iter())[1:]
    ):
        raise ValueError("Expected one movie, episode or music video.")
    check_episode(root, media.stem)
    original = read_bounded(output, SIDECAR_LIMIT) if output.exists() or output.is_symlink() else None
    prior = existing_sidecar(original)
    updated = dict(prior)
    ids = provider_ids(root)
    for provider, key in (("imdb", "imdbId"), ("tmdb", "tmdbId")):
        if provider in ids and key in prior and str(prior[key]) != ids[provider]:
            raise ValueError("The source IDs identify different titles.")
    if "imdb" in ids:
        updated.setdefault("imdbId", ids["imdb"])
    if not prior.get("cast") and prior.get("castSource", "Kodi NFO") == "Kodi NFO":
        found = credits(root)
        if found:
            updated.update(castSource="Kodi NFO", cast=found)
    if updated == prior:
        return "No fields to add."
    payload = (json.dumps(updated, ensure_ascii=False, indent=2) + "\n").encode()
    if len(payload) > SIDECAR_LIMIT:
        raise ValueError("Merged sidecar exceeds the size limit.")
    if not apply:
        return f"Preview: {len(updated.get('cast', []))} credits; IMDb identifier {'present' if 'imdbId' in updated else 'absent'}. Use --apply to save."
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=output.parent, delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        permissions = stat.S_IMODE((output if original is not None else nfo).stat().st_mode)
        temporary.chmod(permissions & 0o666)
        if original is None:
            if os.name == "nt":
                temporary.rename(output)  # Windows rename refuses an existing destination.
            else:
                os.link(temporary, output)
        else:
            if original != read_bounded(output, SIDECAR_LIMIT):
                raise ValueError("The sidecar changed since it was read.")
            temporary.replace(output)
    finally:
        if temporary is not None and temporary.exists():
            temporary.unlink()
    return "Saved the missing fields."


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("media", type=Path)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    try:
        print(import_nfo(args.media, args.apply))
    except (OSError, ET.ParseError, ValueError) as error:
        parser.exit(1, f"Import refused: {error}\n")
