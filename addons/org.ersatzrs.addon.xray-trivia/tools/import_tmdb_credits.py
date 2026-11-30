"""Merge a saved TMDB movie credits response into its neighbouring movie sidecar."""

import argparse
import json
from pathlib import Path
import tempfile


def import_cast(existing, movie_id, response):
    if existing.get("schema_version") != 1:
        raise ValueError("Expected a version 1 X-Ray sidecar.")
    if movie_id <= 0 or type(response.get("id")) is not int or response["id"] != movie_id:
        raise ValueError("The response must match the selected TMDB movie ID.")
    if existing.get("tmdbId", movie_id) != movie_id:
        raise ValueError("This local item already references a different TMDB movie.")
    credits = response.get("cast")
    if not isinstance(credits, list):
        raise ValueError("Expected the TMDB movie credits cast array.")
    ordered = []
    for credit in credits:
        if (not isinstance(credit, dict) or type(credit.get("id")) is not int or credit["id"] <= 0
                or type(credit.get("order")) is not int or credit["order"] < 0
                or not isinstance(credit.get("name"), str) or not credit["name"].strip()
                or not isinstance(credit.get("character"), str)):
            raise ValueError("Expected a cast credit with an ID, order, name and character.")
        ordered.append((credit["order"], credit))
    # Keep the first 20 distinct billed roles. A performer can play several characters.
    protected_names = {
        credit["name"].strip().casefold()
        for credit in existing.get("cast", [])
        if credit.get("isSpoiler") is True
    }
    seen = set()
    cast = []
    for _, credit in sorted(ordered, key=lambda item: item[0]):
        name, role = credit["name"].strip(), credit["character"].strip()
        key = (credit["id"], role)
        if key not in seen:
            seen.add(key)
            entry = {"name": name, "role": role}
            if name.casefold() in protected_names:
                entry["isSpoiler"] = True
            cast.append(entry)
            if len(cast) == 20:
                break
    return {**existing, "tmdbId": movie_id, "castSource": "TMDB", "cast": cast}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sidecar", type=Path)
    parser.add_argument("response", type=Path)
    parser.add_argument("--tmdb-id", type=int, required=True)
    args = parser.parse_args()
    if not args.sidecar.name.lower().endswith(".xray.json"):
        parser.error("Choose the media file's .xray.json sidecar.")
    existing = json.loads(args.sidecar.read_text(encoding="utf-8")) if args.sidecar.exists() else {"schema_version": 1}
    result = import_cast(existing, args.tmdb_id, json.loads(args.response.read_text(encoding="utf-8")))
    with tempfile.NamedTemporaryFile("w", dir=args.sidecar.parent, encoding="utf-8", delete=False) as stream:
        temporary = Path(stream.name)
        try:
            json.dump(result, stream, ensure_ascii=False, separators=(",", ":"))
            stream.write("\n")
            stream.close()
            temporary.replace(args.sidecar)
        finally:
            temporary.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
