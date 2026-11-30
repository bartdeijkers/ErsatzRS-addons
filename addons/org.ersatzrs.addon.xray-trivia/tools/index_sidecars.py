"""Index ErsatzRS media-file paths for the X-Ray add-on. Python 3.9+, stdlib only."""

import argparse
import contextlib
import itertools
import json
import os
from pathlib import Path, PurePosixPath, PureWindowsPath
import re
import sqlite3
import sys
import tempfile


FILES = """
SELECT i.Id, l.MediaSourceId, f.Path
  FROM MediaFile AS f
  JOIN MediaVersion AS v ON v.Id = f.MediaVersionId
  JOIN MediaItem AS i ON i.Id IN (v.MovieId, v.EpisodeId, v.MusicVideoId,
                                 v.OtherVideoId, v.SongId, v.ImageId, v.RemoteStreamId)
  JOIN LibraryPath AS lp ON lp.Id = i.LibraryPathId
  JOIN Library AS l ON l.Id = lp.LibraryId
 ORDER BY i.Id, v.Id, f.Id
"""


def absolute(value):
    if not isinstance(value, str) or not value or any(ord(c) < 32 for c in value):
        return None
    if value.replace("\\", "/").startswith(("//?/", "//./")):
        return None
    windows = PureWindowsPath(value)
    if windows.is_absolute():
        result = windows
    elif value.startswith("/"):
        result = PurePosixPath(value)
    else:
        return None
    return None if ".." in result.parts else result


def mapped(path, mappings, provider=False):
    for source, dest in mappings:
        if type(path) is not type(source):
            continue
        if provider and isinstance(source, PurePosixPath):
            before = str(source).rstrip("/") + "/"
            matches = re.match(re.escape(before), str(path), re.ASCII | re.IGNORECASE)
            if not matches:
                continue
            tail = path.parts[len(source.parts):]
        elif path.is_relative_to(source):
            tail = path.relative_to(source).parts
        else:
            continue
        if tail:
            if isinstance(dest, PureWindowsPath) and isinstance(source, PurePosixPath):
                if any(re.search(r'[\\:*?"<>|]', part) or part.endswith((" ", ".")) for part in tail):
                    raise ValueError("mapped filename cannot be represented on Windows")
            return dest.joinpath(*tail)
    return path


def mapping(source, dest):
    origin, target = absolute(source), absolute(dest)
    if origin is None or target is None:
        raise ValueError("path mappings need absolute roots without parent traversal")
    return origin, target


def provider_maps(db):
    result = {}
    for provider in ("Plex", "Jellyfin", "Emby"):
        rows = db.execute(
            f"SELECT {provider}MediaSourceId, {provider}Path, LocalPath "
            f"FROM {provider}PathReplacement ORDER BY Id"
        )
        for owner, source, target in rows:
            if source and target:
                result.setdefault(owner, []).append(mapping(source, target))
    return result


@contextlib.contextmanager
def writer_lock(directory):
    # The lock survives process death as an ordinary unlocked file.
    with (directory / ".writer-lock").open("a+b") as lock:
        if os.name == "nt":
            import msvcrt

            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl

            fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def build_index(database, data_dir, mounts=()):
    index = data_dir / "sidecar-index"
    native = PureWindowsPath if os.name == "nt" else PurePosixPath
    if any(not isinstance(target, native) for _, target in mounts):
        raise ValueError("--map target must be absolute on the add-on host")
    index.mkdir(parents=True, exist_ok=True)
    if index.is_symlink():
        raise ValueError("sidecar-index must be a directory owned by the add-on")
    kept = set()
    skipped = written = removed = 0
    uri = database.resolve(strict=True).as_uri() + "?mode=ro"
    with writer_lock(index), tempfile.TemporaryDirectory(dir=index) as tmp:
        stage = Path(tmp)
        with contextlib.closing(sqlite3.connect(uri, uri=True, timeout=5)) as db:
            db.execute("PRAGMA query_only = ON")
            db.execute("BEGIN")
            providers = provider_maps(db)
            for item, group in itertools.groupby(db.execute(FILES), key=lambda row: row[0]):
                paths = {}
                for _, owner, filename in group:
                    if item <= 0:
                        raise ValueError("media version has an invalid item association")
                    original = absolute(filename)
                    if original is None or not original.name or filename.endswith(("/", "\\")):
                        skipped += 1
                        continue
                    local = mapped(original, providers.get(owner, ()), provider=True)
                    target = mapped(local, mounts)
                    if not isinstance(target, native):
                        skipped += 1
                        continue
                    sidecar = target.with_suffix(".xray.json")
                    value = str(sidecar)
                    if len(value.encode("utf-16-le")) // 2 > 4096:
                        raise ValueError(f"sidecar path too long for item {item}")
                    paths.setdefault(sidecar, value)
                    if len(paths) > 128:
                        raise ValueError(f"too many distinct sidecars for item {item}")
                if not paths:
                    continue
                name = f"{item}.json"
                pointer = {"schema_version": 1, "paths": list(paths.values())}
                raw = (json.dumps(pointer, ensure_ascii=False, separators=(",", ":")) + "\n").encode()
                if len(raw) > 65536:
                    raise ValueError(f"sidecar index exceeds 64 KiB for item {item}")
                kept.add(name)
                previous = index / name
                if not previous.is_symlink() and previous.is_file():
                    if previous.stat().st_size == len(raw) and previous.read_bytes() == raw:
                        continue
                (stage / name).write_bytes(raw)
        for file in stage.iterdir():
            os.replace(file, index / file.name)
            written += 1
        for file in index.iterdir():
            if re.fullmatch(r"[1-9][0-9]*\.json", file.name) and file.name not in kept:
                file.unlink()
                removed += 1
    return len(kept), written, removed, skipped


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", required=True, type=Path)
    parser.add_argument("--data-dir", type=Path, default=os.environ.get("ERSATZRS_ADDON_DATA_DIR"))
    parser.add_argument("--map", action="append", nargs=2, metavar=("FROM", "TO"), default=[])
    args = parser.parse_args()
    if args.data_dir is None:
        parser.error("set ERSATZRS_ADDON_DATA_DIR or supply --data-dir")
    try:
        totals = build_index(args.database, args.data_dir, [mapping(*m) for m in args.map])
    except (OSError, ValueError, sqlite3.Error) as error:
        print(f"Index failed: {error}", file=sys.stderr)
        return 1
    print("Indexed %d items; updated %d, removed %d stale pointers, skipped %d non-local paths." % totals)
    return 0


if __name__ == "__main__":
    sys.exit(main())
