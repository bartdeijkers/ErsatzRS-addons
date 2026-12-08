"""Internet Archive add-on: source parsing, listing, records and playback plans.

Every provider response is a synthetic fixture; no test contacts archive.org.
"""
from __future__ import annotations

import json
import os
import pathlib
import platform
import shutil
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "addons" / "org.ersatzrs.addon.internet-archive"
HARNESS = ROOT / "tests" / "fixtures" / "internet-archive" / "harness.mts"
VALIDATOR = ROOT / "tools" / "validator" / "ersatzrs-addon-validator-x86_64-unknown-linux-gnu"
METADATA = "https://archive.org/metadata/"
SEARCH = "https://archive.org/advancedsearch.php"

REMOTE_STREAM_V4_FIELDS = {
    "id", "url", "title", "duration_seconds", "thumbnail_url", "is_live", "plot",
    "year", "release_date", "content_rating", "genres", "tags", "collection",
    "people", "producers", "original_broadcasters", "broadcasters", "provider_id",
    "availability", "availability_reason", "content_kind", "original_title",
    "sort_title", "outline", "tagline", "show_title", "season", "episode", "guids",
    "additional_image_urls", "parent_provider_id", "fragment_start_seconds",
    "fragment_end_seconds", "liveness",
}


def video_item(identifier: str, files: list[dict], **metadata) -> dict:
    return {
        "metadata": {"identifier": identifier, "mediatype": "movies", **metadata},
        "files": files,
    }


SERIES = video_item(
    "fixture-series",
    [
        {"name": "episode_02.avi", "source": "original", "format": "Cinepack", "length": "1500.2"},
        {"name": "episode_02.mp4", "source": "derivative", "original": "episode_02.avi", "format": "h.264", "height": "480"},
        {"name": "episode_02.ogv", "source": "derivative", "original": "episode_02.avi", "format": "Ogg Video"},
        {"name": "episode_01.mpeg", "source": "original", "format": "MPEG2", "length": "1400"},
        {"name": "episode_01_512kb.mp4", "source": "derivative", "original": "episode_01.mpeg", "format": "512Kb MPEG4"},
        {"name": "episode_01.gif", "source": "derivative", "original": "episode_01.mpeg", "format": "Animated GIF"},
        {"name": "fixture-series.thumbs/episode_01_000001.jpg", "source": "derivative", "format": "Thumbnail"},
        {"name": "episode_01.srt", "source": "original", "format": "SubRip"},
    ],
    title="Fixture Series",
    date="1987-05-02",
    description="<div>First line.</div><div>Second &amp; last.</div>",
    subject="history; television;History",
    creator="Fixture Studio",
    collection=["classic_tv", "television"],
    language="eng",
)

SINGLE = video_item(
    "fixture-single",
    [
        {"name": "programme.mp4", "source": "original", "format": "h.264", "length": "61.5"},
        {"name": "programme.ogv", "source": "derivative", "original": "programme.mp4", "format": "Ogg Video"},
    ],
    title="Fixture Single",
    date="1994",
    runtime="25:47:00",
)

COLLECTION = {"metadata": {"identifier": "fixture-collection", "mediatype": "collection", "title": "Fixture Collection"}}
FIRST = {"identifier": "first-item", "title": "First", "date": "1990-01-01T00:00:00Z", "runtime": "22:44",
         "collection": ["feature_films"]}
SECOND = {"identifier": "second-item", "title": "Second", "subject": ["a", "b"]}
THIRD = {"identifier": "third-item", "title": "Third", "runtime": "1:05:12"}


def search_page(*docs: dict, total: int | None = None) -> dict:
    return {"response": {"numFound": len(docs) if total is None else total, "start": 0, "docs": list(docs)}}


ALL_RESULTS = search_page(FIRST, SECOND, THIRD)


def runtime_command() -> list[str] | None:
    deno = shutil.which("deno")
    if deno:
        return [deno, "run", "--quiet", "--no-prompt", "--allow-read", "--allow-write", str(HARNESS)]
    node = shutil.which("node")
    if node:
        return [node, "--no-warnings", str(HARNESS)]
    return None


@unittest.skipUnless(runtime_command(), "Deno or Node.js is required")
class InternetArchiveTests(unittest.TestCase):
    def harness(self, request: dict):
        result = subprocess.run(
            runtime_command(), input=json.dumps(request), encoding="utf-8",
            capture_output=True, check=False, cwd=ROOT,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def records(self, op: str, url: str, responses: list, **extra) -> tuple[list[dict], list[str]]:
        result = self.harness({"op": op, "url": url, "responses": responses, **extra})
        return [json.loads(line) for line in result["lines"].splitlines()], result["fetched"]

    def test_accepts_item_file_collection_and_search_links_only(self) -> None:
        cases = {
            "https://archive.org/details/fixture-series": {"kind": "details", "identifier": "fixture-series"},
            "https://www.archive.org/details/fixture-series/episode_01.mpeg":
                {"kind": "details", "identifier": "fixture-series", "file": "episode_01.mpeg"},
            "https://archive.org/details/fixture/sub%20dir/a%20b.mp4":
                {"kind": "details", "identifier": "fixture", "file": "sub dir/a b.mp4"},
            "https://archive.org/search?query=bob+ross": {"kind": "search", "query": "bob ross"},
            "https://archive.org/search.php?query=collection%3Aprelinger": {"kind": "search", "query": "collection:prelinger"},
        }
        for url, expected in cases.items():
            with self.subTest(url=url):
                self.assertEqual(self.harness({"op": "source", "url": url}), expected)
        for url in [
            "https://example.test/details/fixture",
            "https://archive.org.example.test/details/fixture",
            "https://user:secret@archive.org/details/fixture",
            "https://archive.org/details/@uploader",
            "https://archive.org/details/fixture/../../etc",
            "https://archive.org/search?query=",
            "https://archive.org/about",
            "ftp://archive.org/details/fixture",
        ]:
            with self.subTest(url=url):
                self.assertEqual(self.harness({"op": "source", "url": url}), {"error": "unsupported-url"})

    def test_parses_free_text_runtime_and_dates(self) -> None:
        self.assertEqual(
            self.harness({"op": "runtime", "values": ["22:44", "1:05:12", "25:47:00", "1485.05", "25 min", "soon", "0:00"]}),
            [1364, 3912, 1547, 1485, 1500, None, None],
        )
        self.assertEqual(
            self.harness({"op": "date", "values": ["1994", "1994-03", "1994-03-12", "1990-01-01T00:00:00Z", "1994-02-30", "circa 1950", "0999"]}),
            [{"year": 1994}, {"year": 1994}, {"year": 1994, "date": "1994-03-12"},
             {"year": 1990, "date": "1990-01-01"}, {"year": 1994}, {}, {}],
        )

    def test_one_programme_per_uploaded_video_with_the_most_portable_file(self) -> None:
        found = self.harness({"op": "programmes", "files": SERIES["files"]})
        self.assertEqual([(p["original"], p["playable"]) for p in found], [
            ("episode_01.mpeg", "episode_01_512kb.mp4"),
            ("episode_02.avi", "episode_02.mp4"),
        ])
        self.assertEqual(found[1]["durationSeconds"], 1500)
        self.assertEqual(found[1]["height"], 480)

    def test_multi_video_item_lists_each_programme_with_shared_metadata(self) -> None:
        url = "https://archive.org/details/fixture-series"
        rows, fetched = self.records("media-list", url, [[METADATA, SERIES]])
        self.assertEqual(fetched, [METADATA + "fixture-series"])
        self.assertEqual(rows[0]["record_type"], "list")
        self.assertEqual(rows[0]["name"], "Fixture Series")
        items = rows[1:]
        self.assertEqual([item["provider_id"] for item in items],
                         ["fixture-series/episode_01.mpeg", "fixture-series/episode_02.avi"])
        self.assertEqual(items[0]["source_url"], url + "/episode_01.mpeg")
        self.assertEqual(items[0]["title"], "Fixture Series – episode 01")
        self.assertEqual([item["rank"] for item in items], [0, 1])
        self.assertTrue(all(item["kind"] == "remote_stream" and item["liveness"] == "finite" for item in items))
        self.assertEqual(items[1]["content_kind"], "television_episode")
        metadata = items[0]["metadata"]
        self.assertEqual(metadata["plot"], "First line.\n\nSecond & last.")
        self.assertEqual(metadata["release_date"], "1987-05-02")
        self.assertEqual(metadata["tags"], ["history", "television"])
        self.assertEqual(metadata["people"], [{"name": "Fixture Studio", "role": "Creator", "order": 0}])
        self.assertEqual(metadata["artwork"], [{"url": "https://archive.org/services/img/fixture-series", "role": "thumb"}])
        self.validate(rows)

    def test_file_link_selects_only_that_programme(self) -> None:
        rows, _ = self.records("media-list", "https://archive.org/details/fixture-series/episode_02.mp4",
                               [[METADATA, SERIES]])
        self.assertEqual([row["provider_id"] for row in rows[1:]], ["fixture-series/episode_02.avi"])

    def test_single_video_item_uses_the_item_identity(self) -> None:
        rows, _ = self.records("media-list", "https://archive.org/details/fixture-single", [[METADATA, SINGLE]])
        self.assertEqual(rows[1]["provider_id"], "fixture-single")
        self.assertEqual(rows[1]["source_url"], "https://archive.org/details/fixture-single")
        self.assertEqual(rows[1]["duration_seconds"], 62)
        self.assertEqual(rows[1]["year"], 1994)
        self.assertEqual(rows[1]["content_kind"], "auto")
        self.validate(rows)

    def test_withdrawn_item_stays_visible_as_unavailable(self) -> None:
        dark = {"is_dark": True, "metadata": {"identifier": "gone", "title": "Gone"}}
        rows, _ = self.records("media-list", "https://archive.org/details/gone", [[METADATA, dark]])
        self.assertEqual(rows[1]["availability"], "unavailable")
        self.assertEqual(rows[1]["availability_reason_code"], "unavailable")
        restricted = video_item("lent", SINGLE["files"], title="Lent", **{"access-restricted-item": "true"})
        rows, _ = self.records("media-list", "https://archive.org/details/lent", [[METADATA, restricted]])
        self.assertEqual(rows[1]["availability_reason_code"], "content_restricted")
        self.validate(rows)

    def test_collection_and_search_records_follow_both_contracts(self) -> None:
        responses = [[METADATA, COLLECTION], [SEARCH, ALL_RESULTS]]
        rows, fetched = self.records("media-list", "https://archive.org/details/fixture-collection", responses)
        self.assertIn("q=%28collection%3A%28fixture-collection%29%29+AND+mediatype%3A%28movies%29", fetched[1])
        self.assertIn("sort%5B%5D=identifier+asc", fetched[1])
        self.assertIn("rows=1000&page=1&output=json", fetched[1])
        self.assertEqual(rows[0]["name"], "Fixture Collection")
        self.assertEqual([row["provider_id"] for row in rows[1:]], ["first-item", "second-item", "third-item"])
        self.assertEqual(rows[1]["content_kind"], "movie")
        self.assertEqual(rows[1]["duration_seconds"], 1364)
        self.assertEqual(rows[3]["duration_seconds"], 3912)
        self.validate(rows)

        search = "https://archive.org/search?query=fixture"
        streams, _ = self.records("remote-stream", search, [[SEARCH, ALL_RESULTS]])
        self.assertEqual([row["id"] for row in streams], ["first-item", "second-item", "third-item"])
        for row in streams:
            self.assertLessEqual(set(row), REMOTE_STREAM_V4_FIELDS)
            self.assertEqual(row["liveness"], "finite")
        self.assertEqual(streams[0]["release_date"], "1990-01-01T00:00:00Z")
        self.assertEqual(streams[1]["tags"], ["a", "b"])
        compact, _ = self.records("remote-stream", search, [[SEARCH, ALL_RESULTS]], compact=True)
        self.assertNotIn("tags", compact[1])

    def test_line_separators_are_escaped_in_output(self) -> None:
        odd = dict(FIRST, description="before\u2028after")
        result = self.harness({"op": "media-list", "url": "https://archive.org/search?query=x",
                               "responses": [[SEARCH, search_page(odd)]]})
        self.assertNotIn("\u2028", result["lines"])
        self.assertIn("\\u2028", result["lines"])

    def test_playback_streams_the_chosen_file_with_the_host_seek(self) -> None:
        result = self.harness({"op": "play", "url": "https://archive.org/details/fixture-series/episode_02.avi",
                               "seek": "00:01:30.500", "responses": [[METADATA, SERIES]]})
        self.assertEqual(result["plan"]["input"], "https://archive.org/download/fixture-series/episode_02.mp4")
        args = result["args"]
        self.assertEqual(args[args.index("-ss") + 1], "00:01:30.500")
        self.assertLess(args.index("-ss"), args.index("-i"))
        self.assertEqual(args[args.index("-c") + 1], "copy")
        self.assertEqual(args[args.index("-f") + 1], "mpegts")
        self.assertEqual(args[-1], "pipe:1")
        self.assertIn("ErsatzRS-InternetArchive/", args[args.index("-user_agent") + 1])

        first = self.harness({"op": "play", "url": "https://archive.org/details/fixture-series",
                              "seek": "0", "responses": [[METADATA, SERIES]]})
        self.assertEqual(first["plan"]["programme"]["original"], "episode_01.mpeg")
        self.assertNotIn("-ss", first["args"])

        ogg = video_item("ogg", [{"name": "a.ogv", "source": "original", "format": "Ogg Video"}])
        result = self.harness({"op": "play", "url": "https://archive.org/details/ogg", "responses": [[METADATA, ogg]]})
        self.assertEqual(result["args"][result["args"].index("-f") + 1], "matroska")

        dark = {"is_dark": True, "metadata": {}}
        self.assertEqual(self.harness({"op": "play", "url": "https://archive.org/details/gone",
                                       "responses": [[METADATA, dark]]}), {"error": "item-unavailable"})
        self.assertEqual(self.harness({"op": "play", "url": "https://archive.org/search?query=x",
                                       "responses": []}), {"error": "unsupported-url"})

    def test_repeated_search_results_are_listed_once(self) -> None:
        rows, fetched = self.records("media-list", "https://archive.org/search?query=fixture",
                                     [[SEARCH, search_page(FIRST, SECOND, FIRST)]])
        self.assertEqual(len(fetched), 1)
        self.assertEqual([row["provider_id"] for row in rows[1:]], ["first-item", "second-item"])
        self.assertEqual(rows[0]["name"], "Internet Archive: fixture")

    # -- media-list.import.v1 -------------------------------------------------

    def discover(self, url: str, responses: list, cursor: str | None = None, max_items: int = 250,
                 max_output_bytes: int = 4 * 1024 * 1024, capability: str = "media-list.list.v6"):
        request = {"source_url": url, "record_capability": capability,
                   "limits": {"max_items": max_items, "max_output_bytes": max_output_bytes}}
        if cursor is not None:
            request["cursor"] = cursor
        result = self.harness({"op": "discover", "request": request, "responses": responses})
        if "error" in result:
            return result
        return [json.loads(line) for line in result["lines"].split("\n") if line], result["fetched"]

    def walk(self, url: str, responses: list, **limits) -> tuple[list[list[dict]], list[str]]:
        pages, fetched, cursor = [], [], None
        for _ in range(50):
            rows, calls = self.discover(url, responses, cursor, **limits)
            pages.append(rows)
            fetched += calls
            header = rows[0]
            self.assertEqual(header["record_type"], "page")
            if header["complete"]:
                self.assertNotIn("next_cursor", header)
                return pages, fetched
            self.assertLessEqual(len(header["next_cursor"].encode()), 4096)
            self.assertNotEqual(header["next_cursor"], cursor)
            cursor = header["next_cursor"]
        self.fail("discovery did not complete")

    def test_discover_pages_a_collection_with_stable_ranks(self) -> None:
        responses = [
            [METADATA, COLLECTION],
            ["rows=2&page=1&", search_page(FIRST, SECOND, total=3)],
            ["rows=2&page=2&", search_page(THIRD, total=3)],
        ]
        pages, fetched = self.walk("https://archive.org/details/fixture-collection", responses, max_items=2)
        self.assertEqual(len(pages), 2)
        self.assertEqual(pages[0][1]["record_type"], "list")
        self.assertEqual(pages[0][1]["name"], "Fixture Collection")
        self.assertFalse(any(row["record_type"] == "list" for row in pages[1]))
        items = [row for page in pages for row in page if row["record_type"] == "item"]
        self.assertEqual([(row["provider_id"], row["rank"]) for row in items],
                         [("first-item", 0), ("second-item", 1), ("third-item", 2)])
        self.assertEqual({row["metadata"]["collection"] for row in items}, {"Fixture Collection"})
        self.assertEqual(pages[0][0]["total_hint"], 3)
        self.assertIsNone(pages[0][0]["revision_token"])
        self.assertTrue(any("rows=2&page=2&" in url for url in fetched))
        self.validate([row for page in pages for row in page[1:]])

    def test_discover_splits_a_search_page_at_the_output_limit(self) -> None:
        docs = [dict(identifier=f"item-{index:02d}", title=f"Item {index}", description="x" * 3900)
                for index in range(30)]
        pages, fetched = self.walk("https://archive.org/search?query=long", [[SEARCH, search_page(*docs)]],
                                   max_output_bytes=64 * 1024)
        self.assertGreater(len(pages), 1)
        for page in pages:
            self.assertLessEqual(sum(len(json.dumps(row)) + 1 for row in page), 64 * 1024)
        items = [row for page in pages for row in page if row["record_type"] == "item"]
        self.assertEqual([row["provider_id"] for row in items], [doc["identifier"] for doc in docs])
        self.assertEqual([row["rank"] for row in items], list(range(30)))
        # Resuming inside the same search page refetches that page only.
        self.assertTrue(all("page=1&" in url for url in fetched))

    def test_discover_pages_an_items_programmes(self) -> None:
        pages, _ = self.walk("https://archive.org/details/fixture-series", [[METADATA, SERIES]], max_items=1)
        items = [row for page in pages for row in page if row["record_type"] == "item"]
        self.assertEqual([(row["provider_id"], row["rank"]) for row in items],
                         [("fixture-series/episode_01.mpeg", 0), ("fixture-series/episode_02.avi", 1)])
        self.assertEqual(pages[0][0]["total_hint"], 2)

    def test_discover_rejects_foreign_cursors_and_record_schemas(self) -> None:
        for cursor in ["not json", '{"t":"x"}', '{"t":"s","p":-1,"n":2,"k":0,"r":0}', '{"t":"o","o":9,"r":9}']:
            with self.subTest(cursor=cursor):
                result = self.discover("https://archive.org/details/fixture-series", [[METADATA, SERIES]], cursor)
                self.assertEqual(result["error"], "invalid-cursor")
        result = self.discover("https://archive.org/details/fixture-series", [[METADATA, SERIES]],
                               '{"t":"s","p":0,"n":2,"k":0,"r":0}')
        self.assertEqual(result["error"], "invalid-cursor")
        result = self.discover("https://archive.org/details/fixture-series", [], capability="media-list.list.v4")
        self.assertEqual(result["error"], "unsupported-record-capability")

    def enrich(self, item: dict, responses: list) -> list[dict]:
        request = {"source_url": "https://archive.org/details/fixture-collection",
                   "record_capability": "media-list.list.v6", "provider_id": item["provider_id"],
                   "overview_fingerprint": "fixture", "item": item}
        result = self.harness({"op": "enrich", "request": request, "responses": responses})
        return [json.loads(line) for line in result["lines"].split("\n") if line]

    def stub(self, provider_id: str, url: str, rank: int = 4) -> dict:
        return {"record_type": "item", "provider_id": provider_id, "rank": rank, "display_title": "Stub",
                "title": "Stub", "kind": "remote_stream", "source_url": url, "availability": "available",
                "content_kind": "auto", "metadata": {"collection": "Fixture Collection"}}

    def test_enrich_completes_a_collection_stub_from_the_item(self) -> None:
        rows = self.enrich(self.stub("fixture-series", "https://archive.org/details/fixture-series"),
                           [[METADATA, SERIES]])
        self.assertEqual(rows[0], {"record_type": "outcome", "outcome": "complete"})
        item = rows[1]
        self.assertEqual((item["provider_id"], item["rank"]), ("fixture-series", 4))
        self.assertEqual(item["source_url"], "https://archive.org/details/fixture-series")
        self.assertEqual(item["title"], "Fixture Series")
        self.assertEqual(item["duration_seconds"], 1400)
        self.assertEqual(item["metadata"]["collection"], "Fixture Collection")
        self.assertEqual(item["metadata"]["plot"], "First line.\n\nSecond & last.")
        self.validate([{"record_type": "list", "provider_id": "x", "name": "x"}, item])

    def test_enrich_keeps_a_single_programme_identity(self) -> None:
        url = "https://archive.org/details/fixture-series/episode_02.avi"
        rows = self.enrich(self.stub("fixture-series/episode_02.avi", url), [[METADATA, SERIES]])
        self.assertEqual(rows[0]["outcome"], "complete")
        self.assertEqual(rows[1]["provider_id"], "fixture-series/episode_02.avi")
        self.assertEqual(rows[1]["duration_seconds"], 1500)

    def test_enrich_reports_withdrawn_items_as_unavailable(self) -> None:
        for document in [{}, {"is_dark": True, "metadata": {"title": "Gone"}},
                         video_item("fixture-series", [{"name": "readme.txt", "source": "original"}])]:
            with self.subTest(document=document):
                rows = self.enrich(self.stub("fixture-series", "https://archive.org/details/fixture-series"),
                                   [[METADATA, document]])
                self.assertEqual(rows[0]["outcome"], "unavailable")
                self.assertEqual((rows[1]["provider_id"], rows[1]["availability"]), ("fixture-series", "unavailable"))
                self.assertEqual(rows[1]["availability_reason_code"], "unavailable")

    def test_enrich_failures_never_carry_an_item(self) -> None:
        stub = self.stub("fixture-series", "https://archive.org/details/fixture-series")
        rows = self.enrich(stub, [[METADATA, {"__error": "provider-rate-limited", "retry": 30}]])
        self.assertEqual(rows, [{"record_type": "outcome", "outcome": "transient_failure",
                                 "code": "provider-rate-limited", "retry_after_seconds": 30}])
        rows = self.enrich(stub, [[METADATA, {"__error": "provider-unreachable"}]])
        self.assertEqual(rows, [{"record_type": "outcome", "outcome": "transient_failure", "code": "provider-unreachable"}])
        rows = self.enrich(stub, [[METADATA, {"__error": "provider-invalid-response"}]])
        self.assertEqual(rows, [{"record_type": "outcome", "outcome": "permanent_failure",
                                 "code": "provider-invalid-response"}])
        rows = self.enrich(self.stub("x", "https://example.test/x"), [])
        self.assertEqual(rows, [{"record_type": "outcome", "outcome": "permanent_failure", "code": "missing-item-url"}])

    def test_seek_values(self) -> None:
        self.assertEqual(
            self.harness({"op": "seek", "values": ["", "{seek}", "0", "00:00:00.000", "12.5", "01:02:03.250", "-5", "1;rm"]}),
            [None, None, None, None, "12.5", "01:02:03.250", "invalid", "invalid"],
        )

    # -- subtitles ----------------------------------------------------------

    def assert_host_readable_srt(self, text: str) -> None:
        """Mirror the host's strict SRT reader: numbered blocks, one timing
        line with start before end, at least one text line."""
        blocks = [block.split("\n") for block in text.strip("\n").split("\n\n")]
        self.assertTrue(blocks)
        for number, block in enumerate(blocks, start=1):
            self.assertGreaterEqual(len(block), 3, block)
            self.assertEqual(block[0], str(number))
            start, end = block[1].split(" --> ")
            self.assertRegex(start, r"^\d{2}:\d{2}:\d{2},\d{3}$")
            self.assertLess(start, end)
            self.assertTrue(all(line.strip() and "-->" not in line for line in block[2:]), block)

    def test_detects_subtitle_language_from_file_names(self) -> None:
        values = [
            ["programme.en.srt", "programme"], ["programme.nl-NL.vtt", "programme"],
            ["programme.eng.srt", "programme"], ["programme_ENG.srt", "programme"],
            ["Orlacs.Hande.1924.Wiene English.srt", None], ["subtitles_nederlands.srt", None],
            ["Film.Deutsch.srt", None], ["programme.srt", "programme"], ["Do_it.srt", None],
            ["The_Fin.srt", None], ["Movie.fin.srt", None], ["Le_Film_francais.srt", None],
        ]
        self.assertEqual(self.harness({"op": "language", "values": values}),
                         ["en", "nl", "en", "en", "en", "nl", "de", None, None, None, "fi", "fr"])

    def test_subtitle_candidates_exclude_automatic_private_and_foreign_tracks(self) -> None:
        files = [
            {"name": "film.mp4", "source": "original", "format": "h.264"},
            {"name": "film.asr.srt", "source": "original", "format": "SubRip"},
            {"name": "film.asr.vtt", "source": "derivative", "original": "film_intermediate_asr.json"},
            {"name": "film.en.vtt", "source": "original", "format": "Web Video Text Tracks"},
            {"name": "film.en.asr.srt", "source": "derivative", "original": "film.en.vtt", "format": "SubRip"},
            {"name": "film.en.srt", "source": "original", "format": "SubRip"},
            {"name": "film.de.auto.srt", "source": "original", "format": "SubRip"},
            {"name": "film.fr.srt", "source": "original", "format": "SubRip", "private": "true"},
            {"name": "film.srt", "source": "original", "format": "SubRip"},
        ]
        found = self.harness({"op": "candidates", "files": files, "single": True})
        self.assertEqual([(c["name"], c["language"], c["format"]) for c in found],
                         [("film.en.srt", "en", "srt"), ("film.en.vtt", "en", "vtt")])

    def test_multi_video_items_only_use_the_programmes_own_tracks(self) -> None:
        files = [
            {"name": "part_one.mp4", "source": "original", "format": "h.264"},
            {"name": "part_two.mp4", "source": "original", "format": "h.264"},
            {"name": "part_one.en.srt", "source": "original"},
            {"name": "part_two.en.srt", "source": "original"},
            {"name": "english.srt", "source": "original"},
        ]
        found = self.harness({"op": "candidates", "files": files, "single": False, "programme": 1})
        self.assertEqual([c["name"] for c in found], ["part_two.en.srt"])

    def test_converts_webvtt_and_cleans_srt(self) -> None:
        vtt = ("WEBVTT\nKind: captions\nLanguage: en\n\nNOTE a comment\n\nSTYLE\n::cue { color: red }\n\n"
               "intro\n00:01.500 --> 00:03.000 align:start\n<v Narrator>Hello &amp; <i>welcome</i></v>\n\n"
               "00:00:04.000 --> 00:00:04.000\nzero length\n\n"
               "00:00:05.000 --> 00:00:06.250\n<c.yellow>Second</c>\n   \n")
        srt = self.harness({"op": "to-srt", "text": vtt, "format": "vtt"})
        self.assertEqual(srt, "1\n00:00:01,500 --> 00:00:03,000\nHello & <i>welcome</i>\n\n"
                              "2\n00:00:05,000 --> 00:00:06,250\nSecond\n")
        self.assert_host_readable_srt(srt)
        messy = "\ufeff7\r\n00:00:02,5 --> 00:00:03,000\r\nB\r\n\r\n\r\n3\r\n0:00:01,000 --> 0:00:02,000\r\nA\r\n"
        srt = self.harness({"op": "to-srt", "text": messy, "format": "srt"})
        self.assertEqual(srt, "1\n00:00:01,000 --> 00:00:02,000\nA\n\n2\n00:00:02,500 --> 00:00:03,000\nB\n")
        self.assertIsNone(self.harness({"op": "to-srt", "text": "WEBVTT\n\n", "format": "vtt"}))

    def test_runtime_info_reports_a_bounded_tool_version(self) -> None:
        line = self.harness({"op": "runtime-info"})
        self.assertRegex(json.loads(line)["tool_version"], r"^internet-archive-\d+\.\d+\.\d+$")

    def subtitle_request(self, staging: str, languages: list[str], url: str = "https://archive.org/details/fixture-film") -> dict:
        return {
            "source_url": url, "provider_id": "fixture-film", "context_fingerprint": "a" * 64,
            "tool_version": "internet-archive-0.3.1", "options": None, "requested_languages": languages,
            "staging_directory": staging, "maximum_file_bytes": 4096, "maximum_staging_bytes": 8192,
            "timeout_seconds": 120,
        }

    FILM = video_item("fixture-film", [
        {"name": "film.mp4", "source": "original", "format": "h.264", "length": "90"},
        {"name": "film.en.srt", "source": "original", "format": "SubRip", "size": "60"},
        {"name": "film.nl.vtt", "source": "original", "format": "Web Video Text Tracks"},
        {"name": "film.de.vtt", "source": "original", "format": "Web Video Text Tracks"},
        {"name": "film.asr.srt", "source": "original", "format": "SubRip"},
    ])

    def test_subtitles_write_requested_manual_tracks(self) -> None:
        with tempfile.TemporaryDirectory() as staging:
            result = self.harness({
                "op": "subtitles", "request": self.subtitle_request(staging, ["nl", "en"]),
                "responses": [[METADATA + "fixture-film", self.FILM]],
                "downloads": [
                    ["film.en.srt", "1\n00:00:01,000 --> 00:00:02,000\nHi\n"],
                    ["film.nl.vtt", "WEBVTT\n\n00:01.000 --> 00:02.000\nHoi\n"],
                ],
            })
            answer = json.loads(result["output"])
            self.assertEqual((answer["provider_id"], answer["context_fingerprint"], answer["tool_version"]),
                             ("fixture-film", "a" * 64, "internet-archive-0.3.1"))
            self.assertEqual([t["language"] for t in answer["subtitles"]], ["nl", "en"])
            for track in answer["subtitles"]:
                self.assertEqual((track["format"], track["provenance"], track["timeline"]), ("srt", "manual", "source"))
                data = (pathlib.Path(staging) / track["relative_path"]).read_bytes()
                self.assertEqual(track["byte_length"], len(data))
                self.assertEqual(track["sha256"], __import__("hashlib").sha256(data).hexdigest())
                self.assert_host_readable_srt(data.decode("utf-8"))
            self.assertEqual(sorted(p.name for p in pathlib.Path(staging).iterdir()),
                             ["subtitles.en.srt", "subtitles.nl.srt"])
            self.assertFalse(any("asr" in url for url in result["fetched"]))

    def test_subtitles_skip_automatic_missing_and_unknown_tracks(self) -> None:
        with tempfile.TemporaryDirectory() as staging:
            word_timed = ("WEBVTT\n\n00:00:00.179 --> 00:00:02.450\n"
                          "okay<00:00:00.840><c> we'll</c><00:00:01.199><c> call</c>\n")
            result = self.harness({
                "op": "subtitles", "request": self.subtitle_request(staging, ["de", "en"]),
                "responses": [[METADATA + "fixture-film", self.FILM]],
                "downloads": [["film.de.vtt", word_timed], ["film.en.srt", None]],
            })
            self.assertEqual(json.loads(result["output"])["subtitles"], [])
            self.assertEqual(list(pathlib.Path(staging).iterdir()), [])
            result = self.harness({
                "op": "subtitles", "request": self.subtitle_request(staging, ["ja"]),
                "responses": [[METADATA + "fixture-film", self.FILM]],
            })
            self.assertEqual(json.loads(result["output"])["subtitles"], [])

    def test_subtitles_decode_windows_1252_and_report_rate_limits(self) -> None:
        with tempfile.TemporaryDirectory() as staging:
            result = self.harness({
                "op": "subtitles", "request": self.subtitle_request(staging, ["en"]), "latin1": True,
                "responses": [[METADATA + "fixture-film", self.FILM]],
                "downloads": [["film.en.srt", "1\n00:00:01,000 --> 00:00:02,000\nCaf\u00e9\n"]],
            })
            self.assertIn("Café", (pathlib.Path(staging) / "subtitles.en.srt").read_text(encoding="utf-8"))
            self.assertEqual(json.loads(result["output"])["subtitles"][0]["language"], "en")
        with tempfile.TemporaryDirectory() as staging:
            result = self.harness({
                "op": "subtitles", "request": self.subtitle_request(staging, ["en"]),
                "responses": [[METADATA + "fixture-film", {"__error": "provider-rate-limited", "retry": 30}]],
            })
            self.assertEqual(result["error"], "provider-rate-limited")

    def validate(self, rows: list[dict]) -> None:
        if platform.system() != "Linux" or platform.machine() not in ("x86_64", "AMD64") or not VALIDATOR.is_file():
            return
        with tempfile.TemporaryDirectory() as directory:
            path = pathlib.Path(directory) / "output.ndjson"
            path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
            result = subprocess.run([str(VALIDATOR), "--kind", "media-list-output", str(path)],
                                    capture_output=True, text=True, check=False)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


@unittest.skipIf(os.name == "nt", "POSIX entrypoint")
class InternetArchiveEntrypointTests(unittest.TestCase):
    def run_entrypoint(self, script: str, operation: str, **env) -> subprocess.CompletedProcess:
        environment = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), **env}
        return subprocess.run(["sh", str(PACKAGE / script), operation], capture_output=True,
                              text=True, check=False, env=environment)

    def test_check_reports_one_json_object(self) -> None:
        for script, runtime in [("addon.sh", "deno"), ("addon-node.sh", "node")]:
            with self.subTest(script=script):
                result = self.run_entrypoint(script, "check", FFMPEG_BIN=shutil.which("sh") or "/bin/sh")
                self.assertEqual(result.returncode, 0, result.stderr)
                document = json.loads(result.stdout)
                self.assertEqual(set(document), {"status", "code", "message"})
                expected = "ready" if shutil.which(runtime) else "unavailable"
                self.assertEqual(document["status"], expected)

    def test_missing_ffmpeg_is_unavailable(self) -> None:
        for script, runtime in [("addon.sh", "deno"), ("addon-node.sh", "node")]:
            if not shutil.which(runtime):
                continue
            with self.subTest(script=script):
                document = json.loads(self.run_entrypoint(script, "check").stdout)
                self.assertEqual((document["status"], document["code"]), ("unavailable", "missing-command"))

    def test_failures_end_with_one_structured_stderr_line(self) -> None:
        for script, runtime in [("addon.sh", "deno"), ("addon-node.sh", "node")]:
            if not shutil.which(runtime):
                continue
            with self.subTest(script=script):
                for operation, env, code in [
                    ("bogus", {}, "operation-failed"),
                    ("list", {}, "missing-setting"),
                    ("list", {"ERSATZRS_MEDIA_LIST_URL": "https://example.test/x"}, "unsupported-url"),
                ]:
                    result = self.run_entrypoint(script, operation, **env)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertEqual(json.loads(result.stderr.strip().splitlines()[-1])["code"], code)

    def test_windows_entrypoint_routes_every_operation(self) -> None:
        text = (PACKAGE / "addon.bat").read_text(encoding="utf-8")
        for operation in ("check", "list", "play"):
            self.assertIn(f'if /i "%OPERATION%"=="{operation}" goto :{operation}', text)
        for operation in ("discover", "enrich"):
            self.assertIn(f'if /i "%OPERATION%"=="{operation}" goto :import', text)
        self.assertIn('if /i "%OPERATION%"=="runtime-info" goto :runtime_info', text)
        self.assertIn('if /i "%OPERATION%"=="subtitles" goto :subtitles', text)
        self.assertIn("--allow-net=archive.org", text)

    def test_posix_subtitles_entrypoint_rejects_requests_without_staging(self) -> None:
        if not shutil.which("deno"):
            self.skipTest("Deno is required")
        environment = {"PATH": os.environ.get("PATH", "/usr/bin:/bin")}
        for request in ("{}", '{"staging_directory":"a,b"}', "not json"):
            result = subprocess.run(["sh", str(PACKAGE / "addon.sh"), "subtitles"], input=request,
                                    capture_output=True, text=True, check=False, env=environment)
            self.assertEqual(result.returncode, 64)
            self.assertEqual(json.loads(result.stderr.strip().splitlines()[-1])["code"], "invalid-request")

    def test_runtime_info_entrypoints(self) -> None:
        for script, runtime in [("addon.sh", "deno"), ("addon-node.sh", "node")]:
            if not shutil.which(runtime):
                continue
            with self.subTest(script=script):
                result = subprocess.run(["sh", str(PACKAGE / script), "runtime-info"], input="{}",
                                        capture_output=True, text=True, check=False,
                                        env={"PATH": os.environ.get("PATH", "/usr/bin:/bin")})
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(set(json.loads(result.stdout)), {"tool_version"})


if __name__ == "__main__":
    unittest.main()
