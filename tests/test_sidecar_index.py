import importlib.util
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest


TOOLS = Path(__file__).resolve().parents[1] / "addons/org.ersatzrs.addon.xray-trivia/tools"
spec = importlib.util.spec_from_file_location("index_sidecars", TOOLS / "index_sidecars.py")
indexer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(indexer)


class IndexTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.database = self.root / "library.db"
        self.db = sqlite3.connect(self.database)
        self.addCleanup(self.db.close)
        self.data = self.root / "data"
        self.media = self.root / "media"
        self.media.mkdir()
        self.db.executescript("""
            CREATE TABLE MediaItem(Id INTEGER PRIMARY KEY, LibraryPathId INTEGER);
            CREATE TABLE LibraryPath(Id INTEGER PRIMARY KEY, LibraryId INTEGER);
            CREATE TABLE Library(Id INTEGER PRIMARY KEY, MediaSourceId INTEGER);
            CREATE TABLE MediaVersion(Id INTEGER PRIMARY KEY, MovieId, EpisodeId,
                MusicVideoId, OtherVideoId, SongId, ImageId, RemoteStreamId);
            CREATE TABLE MediaFile(Id INTEGER PRIMARY KEY, MediaVersionId INTEGER, Path TEXT);
            INSERT INTO Library VALUES(1, 11), (2, 22);
            INSERT INTO LibraryPath VALUES(1, 1), (2, 2);
        """)
        for provider in ("Plex", "Jellyfin", "Emby"):
            self.db.execute(f"CREATE TABLE {provider}PathReplacement(Id INTEGER PRIMARY KEY,"
                            f"{provider}MediaSourceId INTEGER, {provider}Path TEXT, LocalPath TEXT)")

    def version(self, kind, item, version, file, library=1):
        self.db.execute("INSERT OR IGNORE INTO MediaItem VALUES (?,?)", (item, library))
        self.db.execute(f"INSERT INTO MediaVersion(Id,{kind}Id) VALUES (?,?)", (version, item))
        self.db.execute("INSERT INTO MediaFile(MediaVersionId,Path) VALUES (?,?)", (version, str(file)))

    def build(self, *maps):
        self.db.commit()
        return indexer.build_index(self.database, self.data, [indexer.mapping(*m) for m in maps])

    def pointer(self, item):
        raw = (self.data / "sidecar-index" / f"{item}.json").read_text(encoding="utf-8")
        data = json.loads(raw)
        self.assertEqual(data["schema_version"], 1)
        return data["paths"]

    def test_all_file_owners_versions_and_same_titles_without_writing_media(self):
        kinds = ("Movie", "Episode", "MusicVideo", "OtherVideo", "Song", "Image", "RemoteStream")
        for n, kind in enumerate(kinds, 1):
            self.version(kind, n, n, self.media / kind / "Same title.mkv")
        self.version("Movie", 1, 100, self.media / "extended" / "Same title.4K.mp4")
        self.db.execute("INSERT INTO MediaFile(MediaVersionId,Path) VALUES(100,?)",
                        (str(self.media / "extended" / "Same title.4K.mp4"),))
        self.assertEqual(self.build(), (7, 7, 0, 0))
        self.assertEqual(self.build(), (7, 0, 0, 0))
        for n, kind in enumerate(kinds, 1):
            self.assertEqual(self.pointer(n)[0], str(self.media / kind / "Same title.xray.json"))
        self.assertEqual(self.pointer(1)[1:], [str(self.media / "extended" / "Same title.4K.xray.json")])
        self.assertEqual(list(self.media.iterdir()), [])
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM MediaFile").fetchone()[0], 9)

    def test_promoted_remote_stream_and_typed_item_share_version(self):
        for kind, typed, remote in (("Episode", 5, 15), ("MusicVideo", 6, 16)):
            self.version(kind, typed, typed, self.media / (kind + ".mkv"))
            self.db.execute("INSERT INTO MediaItem VALUES(?,1)", (remote,))
            self.db.execute("UPDATE MediaVersion SET RemoteStreamId=? WHERE Id=?", (remote, typed))
            self.db.execute("INSERT INTO MediaFile(MediaVersionId,Path) VALUES(?,?)",
                            (typed, "https://example.invalid/remote-stream"))
        self.assertEqual(self.build(), (4, 4, 0, 4))
        for typed, remote, file in ((5, 15, "Episode.xray.json"), (6, 16, "MusicVideo.xray.json")):
            self.assertEqual(self.pointer(typed), [str(self.media / file)])
            self.assertEqual(self.pointer(remote), self.pointer(typed))

    def test_source_owned_maps_then_mount_and_exact_components(self):
        for owner, local in ((11, "alpha"), (22, "beta")):
            self.db.execute("INSERT INTO PlexPathReplacement(PlexMediaSourceId, PlexPath, LocalPath)"
                            " VALUES(?,?,?)", (owner, "/MEDIA/cinema", "/container/" + local))
        self.version("Movie", 1, 1, "/media/cinema/Film.mkv")
        self.version("Movie", 2, 2, "/media/cinema/Film.mkv", library=2)
        self.version("Episode", 3, 3, "/media/cinema-old/Film.mkv")
        self.version("MusicVideo", 4, 4, r"D:\Videos\Music\Song.mkv")
        maps = (("/container", str(self.media)), ("/media", str(self.media / "original")),
                (r"D:\Videos", str(self.media / "windows")))
        self.assertEqual(self.build(*maps), (4, 4, 0, 0))
        for n, tail in enumerate(("alpha/Film", "beta/Film", "original/cinema-old/Film", "windows/Music/Song"), 1):
            self.assertEqual(self.pointer(n), [str(self.media / (tail + ".xray.json"))])

    def test_stale_files_renames_unsafe_paths_and_unrelated_file(self):
        self.version("Movie", 1, 1, self.media / "before.mkv")
        self.version("Episode", 2, 2, self.media / "removed.mkv")
        for n, path in enumerate(("relative/file.mkv", "https://example.invalid/x.mkv",
                                   "/media/../unsafe/file.mp4"), 3):
            self.version("MusicVideo", n, n, path)
        self.assertEqual(self.build(), (2, 2, 0, 3))
        other = self.data / "sidecar-index" / "notes.json"
        other.write_text("operator", encoding="utf8")
        self.db.execute("DELETE FROM MediaFile WHERE MediaVersionId=2")
        self.db.execute("UPDATE MediaFile SET Path=? WHERE MediaVersionId=1", (str(self.media / "after.mkv"),))
        self.assertEqual(self.build(), (1, 1, 1, 3))
        self.assertFalse((self.data / "sidecar-index" / "2.json").exists())
        self.assertEqual(self.pointer(1), [str(self.media / "after.xray.json")])
        self.assertEqual(other.read_text(), "operator")

    def test_failure_during_projection_keeps_previous_pointers(self):
        self.version("Movie", 3, 1, self.media / "first.mkv")
        self.build()
        self.db.execute("DELETE FROM MediaFile WHERE MediaVersionId=1")
        for n in range(129):
            self.version("Episode", 4, n+2, self.media / f"version-{n}.mkv")
        with self.assertRaisesRegex(ValueError, "too many distinct"):
            self.build()
        self.assertEqual(self.pointer(3), [str(self.media / "first.xray.json")])
        self.assertFalse((self.data / "sidecar-index" / "4.json").exists())


if __name__ == "__main__":
    unittest.main()
