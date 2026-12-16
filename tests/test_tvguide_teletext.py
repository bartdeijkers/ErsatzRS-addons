"""Production TV-guide producer: supplied context only; no provider/network calls."""
from __future__ import annotations
import copy
import json
import os
import platform
import pathlib
import shutil
import subprocess
import unittest
from datetime import datetime, timedelta, timezone
try:
    import tomllib
except ModuleNotFoundError:
    import tomli as tomllib

ROOT = pathlib.Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "addons/org.ersatzrs.addon.tvguide-teletext"
RUNTIME = os.environ.get("ERSATZRS_TVGUIDE_TEST_RUNTIME") or (
    "node" if platform.machine().lower().startswith("arm") and platform.machine().lower() != "arm64" else "deno")
CULTURES = {"en-US", "nl", "de-DE", "fr-FR", "it-IT", "pl", "pt-BR", "es-419", "es-ES"}


def programme(item: int, start: str, title: str) -> dict:
    stop = (datetime.fromisoformat(start.replace("Z", "+00:00")) + timedelta(minutes=15)).isoformat().replace("+00:00", "Z")
    return {"identity": {"playout_id": 1, "first_item_id": item}, "start": start,
            "stop": stop, "title": title,
            "custom_title": None, "sub_title": None, "description": None,
            "segments": [{"item_id": item, "media_item_id": item, "start": start,
                          "finish": stop,
                          "in_point_milliseconds": 0, "out_point_milliseconds": 900000}]}


def request() -> dict:
    programmes = [programme(1, "2026-10-25T00:30:00Z", "Café – Émission"),
                  programme(2, "2026-10-25T01:30:00Z", "Later programme")]
    return {"schema_version": 3, "generation": "synthetic-exact-generation",
            "locale": "nl", "timezone": "Europe/Amsterdam", "captured_at": "2026-10-25T00:35:00Z",
            "window": {"start": "2026-10-24T22:00:00Z", "finish": "2026-10-27T23:00:00Z"},
            "channels": [{"id": 1, "number": "1", "name": "Synthetic channel",
                          "programmes": programmes,
                          "context": {"current": programmes[0]["identity"],
                                      "next": programmes[1]["identity"],
                                      "continuing": programmes[0]["identity"],
                                      "later_today": [programmes[1]["identity"]], "ambiguous": False}}]}


@unittest.skipUnless(shutil.which(RUNTIME), "Selected JavaScript runtime is required for the production producer")
class TvGuideTeletextTests(unittest.TestCase):
    def invoke(self, value=None, settings=None, operation="pages", raw=None):
        env = {k: v for k, v in os.environ.items() if not k.startswith("ERSATZRS_ADDON_SETTING_")}
        env.update({"ERSATZRS_ADDON_SETTING_" + k: str(v) for k, v in (settings or {}).items()})
        if RUNTIME == "node" and os.name == "nt":
            cmd = [shutil.which("node"), str(PACKAGE / "libexec/pages.mts"), operation]
        elif os.name == "nt":
            cmd = [os.environ.get("COMSPEC", "cmd.exe"), "/d", "/c", str(PACKAGE / "addon.bat"), operation]
        else:
            cmd = [str(PACKAGE / ("addon-node.sh" if RUNTIME == "node" else "addon.sh")), operation]
        if raw is None:
            raw = json.dumps(value if value is not None else request(), ensure_ascii=False).encode()
        return subprocess.run(cmd, input=raw, capture_output=True, env=env,
                              cwd=ROOT, timeout=20, check=False)

    def produce(self, value=None, settings=None):
        run = self.invoke(value, settings)
        self.assertEqual(run.returncode, 0, run.stderr.decode(errors="replace"))
        return json.loads(run.stdout)

    def reject(self, code, value=None, settings=None, raw=None):
        run = self.invoke(value, settings, raw=raw)
        self.assertNotEqual(run.returncode, 0)
        self.assertEqual(run.stdout, b"")
        error = json.loads(run.stderr)
        self.assertEqual(error["code"], code)
        self.assertEqual(set(error), {"code", "message"})

    @staticmethod
    def text(result):
        return "\n".join(run["content"]["text"] for page in result["service"]["pages"]
                         for row in page["rows"] for run in row["runs"])

    def test_ready_and_unsupported_operation(self):
        run = self.invoke(operation="check")
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(json.loads(run.stdout)["status"], "ready")
        unknown = self.invoke(operation="unknown")
        self.assertNotEqual(unknown.returncode, 0)
        self.assertEqual(unknown.stdout, b"")
        self.assertEqual(json.loads(unknown.stderr)["code"], "unsupported-operation")

    def test_real_entrypoint_complete_v3_context_and_navigation(self):
        result = self.produce()
        self.assertEqual(result["schema_version"], 3)
        service = result["service"]
        self.assertEqual(service["schema_version"], 2)
        self.assertEqual(service["generation"], request()["generation"])
        self.assertEqual(service["initial_page"], 200)
        self.assertEqual(service["language"], "nld")
        text = self.text(result)
        for value in ["Now: Café – Émission", "Next: Later programme", "Continuing: Café – Émission", "Later: Later programme"]:
            self.assertIn(value, text)
        addresses = {(p["address"]["page"], p["address"]["subcode"]) for p in service["pages"]}
        for page in service["pages"]:
            self.assertTrue(all(run["content"]["text"] for row in page["rows"] for run in row["runs"]))
            self.assertEqual({link["role"] for link in page["navigation"]}, {"index", "red", "green", "yellow", "cyan"})
            for link in page["navigation"]:
                target = link["target"]
                self.assertIn((target["page"], target["subcode"]), addresses)
        self.assertEqual(addresses, {(p["page"]["page"], p["page"]["subcode"]) for p in result["authoring"]["pages"]})
        for field in ["page_enhancements", "magazines", "objects", "drcs", "mots", "empty_object_pages"]:
            self.assertEqual(service[field], [])
        self.assertEqual(service["mot_selections"],
                         [{"display": page["address"], "mot": None} for page in service["pages"]])

    def test_episode_cards_and_atlas_directory_share_one_service(self):
        guide = request()
        atlas = [{"page": 202, "interval": 7}, {"page": 201, "source": "1"}]
        guide["page_layout"] = json.dumps(atlas)
        layout = {"version": 1, "count": 1, "limit": 4, "detail": 210,
                  "index": {"art": [], "fields": [[3, 2, 30, 1, "green", "{item0.label}"]]},
                  "synopsis": {"art": [], "fields": [[4, 2, 30, 1, "white", "{synopsis}"]]}}
        settings = {"EDITION_LAYOUT": json.dumps(layout),
                    "EPISODE_DATA": json.dumps({"series": "Example", "seasons": {"1": ["Pilot"]}})}
        guide["channels"][0]["programmes"][0].update(title="Example", sub_title="Pilot", description="First episode")
        result = self.produce(guide, settings)
        pages = {(p["address"]["page"], p["address"]["subcode"]): p for p in result["service"]["pages"]}
        def content(page):
            return [r["content"]["text"] for row in page["rows"] for r in row["runs"]]
        self.assertEqual(result["service"]["initial_page"], 202)
        self.assertIn("S01E01 : Pilot", content(pages[202, 0]))
        self.assertIn("Later programme", content(pages[202, 1]))
        self.assertIn("201 Synthetic channel", content(pages[202, 2]))
        self.assertIn("Now: Example", content(pages[201, 0]))
        self.assertIn("First episode", content(pages[210, 0]))
        meta = {(p["page"]["page"], p["page"]["subcode"]): p for p in result["authoring"]["pages"]}
        self.assertEqual(set(pages), set(meta))
        self.assertEqual(meta[202, 0]["cycle_seconds"], 7)
        for page in pages.values():
            for link in page["navigation"]:
                self.assertIn((link["target"]["page"], link["target"]["subcode"]), pages)
        self.reject("invalid-page-map", guide, {**settings, "PAGE_MAP": json.dumps([{"page": 200}])})
        atlas[1]["page"] = 213
        guide["page_layout"] = json.dumps(atlas)
        self.assertNotEqual(self.invoke(guide, settings).returncode, 0)

    def test_edition_companions_follow_the_active_segment_and_conceal_spoilers(self):
        guide = request()
        first = guide["channels"][0]["programmes"][0]
        first["segments"] = [
            {**first["segments"][0], "finish": "2026-10-25T00:35:00Z"},
            {**first["segments"][0], "start": "2026-10-25T00:35:00Z",
             "media_item_id": 9007199254740993},
        ]
        layout = {"version": 1, "count": 1, "limit": 4, "detail": 210,
                  "index": {"art": [], "fields": [[3, 2, 30, 1, "green", "{xray} {trivia}"]]},
                  "synopsis": {"art": [], "fields": [[4, 2, 30, 1, "white", "{title}"]]},
                  "companion": {"xray": 230, "trivia": 231}}
        catalogue = {
            "series": "", "seasons": {},
            "items": {"1": {"cast": [{"name": "Earlier segment"}]},
                      "9007199254740993": {
                          "imdbId": "tt0000001", "castSource": "Test credits",
                          "cast": [{"name": "Example actor", "role": "Role – Pilot"}],
                          "trivia": [{"text": "Hidden fact"},
                                     {"text": "Visible fact", "isSpoiler": False}],
                      }},
        }
        settings = {"EDITION_LAYOUT": json.dumps(layout), "EPISODE_DATA": json.dumps(catalogue)}
        result = self.produce(guide, settings)
        pages = {p["address"]["page"]: p for p in result["service"]["pages"]}
        def runs(page):
            return {r["content"]["text"]: r["style"]["conceal"] for row in pages[page]["rows"]
                    for r in row["runs"] if r["content"]["kind"] == "text"}
        self.assertIn("Example actor", runs(230))
        self.assertNotIn("Earlier segment", runs(230))
        self.assertIn("Role - Pilot", runs(230))
        self.assertIn("IMDb / tt0000001", runs(231))
        self.assertTrue(runs(231)["Hidden fact"])
        self.assertFalse(runs(231)["Visible fact"])
        self.assertIn({"role": "yellow", "target": {"page": 231, "subcode": 0}},
                      pages[230]["navigation"])

        guide["captured_at"] = "2026-10-25T00:34:59Z"
        earlier = self.produce(guide, settings)
        credit_text = [r["content"]["text"] for p in earlier["service"]["pages"]
                       if p["address"]["page"] == 230
                       for row in p["rows"] for r in row["runs"]
                       if r["content"]["kind"] == "text"]
        self.assertIn("Earlier segment", credit_text)
        self.assertNotIn("Example actor", credit_text)

        layout["companion"]["xray"] = 211
        self.reject("invalid-guide-request", guide, {**settings, "EDITION_LAYOUT": json.dumps(layout)})

    def test_two_profiles_keep_range_theme_zone_and_input_isolated(self):
        guide = request()
        original = copy.deepcopy(guide)
        day = self.produce(guide, {"HEADER": "DAY"})
        night = self.produce(guide, {"PAGE_START": 400, "PAGE_END": 499, "INDEX_PAGE": 410, "THEME": "night", "HEADER": "NIGHT"})
        self.assertEqual(guide, original)
        self.assertEqual(day["authoring"]["theme"]["id"], "classic")
        self.assertEqual(night["authoring"]["theme"]["id"], "night")
        self.assertTrue(all(200 <= p["address"]["page"] <= 299 for p in day["service"]["pages"]))
        self.assertTrue(all(400 <= p["address"]["page"] <= 499 for p in night["service"]["pages"]))
        for result, expected_header in [(day, "DAY"), (night, "NIGHT")]:
            headers = [run["content"]["text"] for page in result["service"]["pages"]
                       for row in page["rows"] if row["row"] == 1 for run in row["runs"]]
            self.assertTrue(headers)
            self.assertEqual(set(headers), {expected_header})
        self.assertEqual(day, self.produce(guide, {"HEADER": "DAY"}))

    def test_dst_fold_keeps_both_local_times_and_offsets(self):
        result = self.produce()
        self.assertIn("02:30 GMT+2", self.text(result))
        self.assertIn("02:30 GMT+1", self.text(result))

    def test_guide_converts_unsupported_characters_before_wrapping(self):
        guide = request()
        channel = guide["channels"][0]
        channel["name"] = "Radio 東京"
        item = channel["programmes"][0]
        item.update(title="Café マー", sub_title="漢字")
        channel["programmes"][1]["custom_title"] = "밤"
        result = self.produce(guide)
        text = self.text(result)
        self.assertIn("Radio (U+6771)(U+4EAC)", text)
        self.assertIn("Now: Café (U+30DE)(U+30FC)", text)
        self.assertIn("Next: (U+BC24)", text)
        self.assertIn("(U+6F22)(U+5B57)", text)
        self.assertEqual(result["service"]["generation"], guide["generation"])
        item.update(start="2026-10-25T18:00:00Z", stop="2026-10-25T18:15:00Z",
                    custom_title="あ" * 8)
        guide["page_layout"] = json.dumps([{"page": 200}, {"page": 201, "source": "1", "range": "early"}])
        text = self.text(self.produce(guide))
        self.assertIn("(U+3042)" * 8, "".join(text.splitlines()))
        self.assertTrue(all(len(line) <= 36 for line in text.splitlines()))

    def test_long_multilingual_title_is_wrapped_without_loss(self):
        guide = request()
        title = "Café Καλημέρα Warszawa München " * 5
        guide["channels"][0]["programmes"][0]["title"] = title
        result = self.produce(guide)
        # A long title's exact code-point sequence survives consecutive wrapped rows.
        flattened = "".join(run["content"]["text"] for p in result["service"]["pages"]
                            if p["address"]["page"] == 201 for r in p["rows"]
                            if 5 <= r["row"] < 20 for run in r["runs"])
        self.assertIn(title, flattened)
        self.assertTrue(all(len(run["content"]["text"]) <= 36 for p in result["service"]["pages"]
                            for r in p["rows"] for run in r["runs"]))

    def test_empty_guide_and_unlisted_context(self):
        guide = request(); guide["channels"] = []
        self.assertIn("No guide channels", self.text(self.produce(guide)))
        guide = request(); channel = guide["channels"][0]; channel["programmes"] = []
        channel["context"] = {"current": None, "next": None, "continuing": None, "later_today": [], "ambiguous": False}
        text = self.text(self.produce(guide))
        self.assertIn("Now: No listed programme", text)
        self.assertIn("No listed programmes", text)
        self.assertNotIn("Café", text)

    def test_explicit_theme_overrides_and_edit_boundaries(self):
        result = self.produce(settings={"THEME": "night", "ACCENT": "yellow", "LAYOUT": "standard", "FOOTER": "My footer"})
        theme = result["authoring"]["theme"]
        self.assertEqual(theme["overrides"], [{"key": "accent", "value": {"kind": "colour", "red": 15, "green": 15, "blue": 0}}, {"key": "layout", "value": {"kind": "layout", "id": "standard"}}])
        self.assertEqual(result["authoring"]["template"], {"id": "tvguide", "revision": "1"})
        for page in result["authoring"]["pages"]:
            regions = {r["id"]: r for r in page["regions"]}
            self.assertEqual(regions["header"]["kind"], "zone")
            self.assertEqual(regions["footer"]["kind"], "zone")
            self.assertEqual(regions["custom"]["kind"], "free")
            self.assertEqual(regions["guide"]["kind"], "generated")
            self.assertEqual(regions["navigation"]["kind"], "generated")
            self.assertEqual({d["region"] for d in page["dynamic_fields"]}, {"title", "guide"})

        blank = self.produce(settings={"HEADER": "", "FOOTER": ""})
        for page in blank["service"]["pages"]:
            self.assertTrue({1, 22}.isdisjoint({row["row"] for row in page["rows"]}))
        for page in blank["authoring"]["pages"]:
            self.assertTrue({"header", "footer"} <= {region["id"] for region in page["regions"]})

    def test_invalid_settings_reject_whole_response(self):
        cases = [("invalid-page-range", {"PAGE_START": 300, "PAGE_END": 299}),
                 ("invalid-page-range", {"INDEX_PAGE": 400}),
                 ("invalid-page-range", {"PAGE_START": 99}),
                 ("invalid-theme", {"THEME": "missing"}),
                 ("invalid-theme-override", {"ACCENT": "black"}),
                 ("invalid-layout", {"LAYOUT": "unknown"}),
                 ("invalid-zone-value", {"HEADER": "x" * 37}),
                 ("invalid-zone-value", {"FOOTER": "bad\nvalue"})]
        for code, values in cases:
            with self.subTest(values=values): self.reject(code, settings=values)

    def test_capacity_and_invalid_input_emit_no_partial_map(self):
        self.reject("guide-capacity", settings={"PAGE_END": 200})
        bad = request(); bad["schema_version"] = 1
        self.reject("invalid-guide-request", bad)
        bad = request(); bad["channels"][0]["context"]["current"] = {"playout_id": 1, "first_item_id": 999}
        self.reject("invalid-guide-reference", bad)
        self.reject("invalid-guide-request", raw=b"\xff")
        self.reject("guide-request-limit", raw=b" " * (4 * 1024 * 1024 + 1))

    def test_complete_multi_day_guide_crosses_subpage_mask_boundary(self):
        guide = request()
        beginning = datetime(2026, 10, 25, 0, 30, tzinfo=timezone.utc)
        programmes = [programme(i + 1, (beginning + timedelta(minutes=20 * i)).isoformat().replace("+00:00", "Z"),
                                f"Programme-{i:03d} " + "Long complete title " * 15) for i in range(150)]
        guide["channels"][0]["programmes"] = list(reversed(programmes))
        result = self.produce(guide)
        pages = [p for p in result["service"]["pages"] if p["address"]["page"] == 201]
        self.assertGreater(len(pages), 80)
        self.assertEqual(pages[79]["address"]["subcode"], 0x79)
        self.assertEqual(pages[80]["address"]["subcode"], 0x100)
        self.assertTrue(all(p["address"]["subcode"] & ~0x3F7F == 0 for p in pages))
        text = self.text(result)
        for i in range(150): self.assertIn(f"Programme-{i:03d}", text)
        for day in ["2026-10-25", "2026-10-26", "2026-10-27"]: self.assertIn(day, text)
        self.assertLess(text.index("2026-10-25"), text.index("2026-10-26"))
        self.assertLess(text.index("2026-10-26"), text.index("2026-10-27"))

    def test_lossless_i64_guide_identities(self):
        guide = request()
        channel = guide["channels"][0]
        channel["id"] = 9223372036854775807
        channel["programmes"][0]["identity"] = {"playout_id": 9223372036854775807, "first_item_id": 9007199254740992}
        channel["programmes"][1]["identity"] = {"playout_id": 9223372036854775807, "first_item_id": 9007199254740993}
        channel["context"] = {"current": channel["programmes"][1]["identity"], "next": None,
                              "continuing": channel["programmes"][1]["identity"],
                              "later_today": [], "ambiguous": False}
        result = self.produce(guide)
        self.assertIn("Now: Later programme", self.text(result))
        self.assertNotIn("Now: Café", self.text(result))
        self.assertTrue(any(field["binding"] == "guide.channel-9223372036854775807"
                            for page in result["authoring"]["pages"] for field in page["dynamic_fields"]))
        bad = request(); bad["channels"][0]["context"]["later_today"] *= 10000
        self.reject("invalid-guide-reference", bad)

    def test_atlas_numbers_sources_subpages_colours_theme_and_cycle(self):
        guide = request()
        second = copy.deepcopy(guide["channels"][0])
        second.update(id=2, number="2", name="Channel Two")
        guide["channels"].append(second)
        layout = [{"page": 215, "title": "Index", "links": {"blue": 221, "green": None, "red": 310},
                   "theme": {"banner": "ATLAS", "accent": "red", "heading": "green"}},
                  {"page": 221, "source": "2", "title": "Guide",
                   "interval": 17, "subpages": [{"part": 1}, {"part": 1, "source": "1", "title": "Late"}]}]
        guide["page_layout"] = json.dumps(layout)
        output = self.produce(guide)
        pages = output["service"]["pages"]
        self.assertEqual([(p["address"]["page"], p["address"]["subcode"]) for p in pages],
                         [(215, 0), (221, 0), (221, 1)])
        self.assertEqual(output["service"]["initial_page"], 215)
        links = {n["role"]: n["target"]["page"] for n in pages[0]["navigation"]}
        self.assertEqual(output["authoring"]["pages"][0]["channel_links"], {"red": 310})
        self.assertNotIn("red", links)
        self.assertEqual(links["cyan"], 221)
        self.assertNotIn("green", links)
        self.assertIn("ATLAS", json.dumps(pages[0]["rows"]))
        self.assertIn("Late", json.dumps(pages[2]["rows"]))
        self.assertEqual(output["authoring"]["pages"][1]["cycle_seconds"], 17)
        self.assertNotIn("cycle_seconds", output["authoring"]["pages"][2])

    def test_atlas_index_lists_library_destinations_without_owning_their_pages(self):
        guide = request()
        extras = [{"page": n, "title": f"Station {n}"} for n in range(316, 308, -1)]
        guide["page_layout"] = json.dumps([{"page": 200, "index_entries": extras}, {"page": 322, "source": "1"}])
        pages = self.produce(guide)["service"]["pages"]
        index = [p for p in pages if p["address"]["page"] == 200]
        self.assertEqual(len(index), 2)
        lines = [[run["content"]["text"] for row in p["rows"] for run in row["runs"]] for p in index]
        self.assertEqual([line for line in lines[0] if "Station" in line],
                         [f"{n} Station {n}" for n in range(309, 317)])
        self.assertTrue(any(line.startswith("322 ") for line in lines[1]))
        self.assertEqual({p["address"]["page"] for p in pages}, {200, 322})
        extras[0]["page"] = 322
        guide["page_layout"] = json.dumps([{"page": 200, "index_entries": extras}, {"page": 322, "source": "1"}])
        self.reject("invalid-page-map", guide)

    def test_atlas_range_uses_the_supplied_local_timezone(self):
        guide = request()
        guide["timezone"] = "Europe/Amsterdam"
        for item, start, stop, title in zip(guide["channels"][0]["programmes"], (17, 21), (18, 22), ("Early", "Late")):
            item.update(start=f"2026-11-25T{start}:00:00Z", stop=f"2026-11-25T{stop}:00:00Z", title=title, custom_title=None)
        guide["page_layout"] = json.dumps([{"page": 200}, {"page": 201, "source": "1", "range": "early",
                                            "subpages": [{"part": 1}, {"part": 1, "range": "late"}]}])
        pages = self.produce(guide)["service"]["pages"]
        self.assertIn("Early", json.dumps(pages[1]["rows"]))
        self.assertNotIn("Late", json.dumps(pages[1]["rows"]))
        self.assertIn("Late", json.dumps(pages[2]["rows"]))
        self.assertNotIn("Early", json.dumps(pages[2]["rows"]))

    def test_atlas_rejects_invalid_whole_edition(self):
        for extra in ({"interval": 0}, {"interval": 601}, {"links": {"red": 900}},
                      {"theme": {"banner": "test", "accent": "x", "heading": "red"}}):
            guide = request()
            guide["page_layout"] = json.dumps([{"page": 200, **extra}])
            self.reject("invalid-page-map", guide)

    def test_channel_assignment_can_move_outside_automatic_profile_range(self):
        guide = request()
        guide["page_layout"] = json.dumps([{"page": 199}, {"page": 899, "source": "1"}])
        pages = self.produce(guide)["service"]["pages"]
        self.assertEqual({p["address"]["page"] for p in pages}, {199, 899})

    def test_manifest_labels_and_permissions(self):
        manifest = tomllib.loads((PACKAGE / "addon.toml").read_text())
        self.assertEqual(manifest["id"], PACKAGE.name)
        self.assertEqual(manifest["permissions"]["network_hosts"], [])
        self.assertFalse(manifest["permissions"]["media_read"])
        self.assertFalse(manifest["permissions"]["managed_ffmpeg"])
        self.assertEqual(manifest["permissions"]["external_commands"], ["deno", "node"])
        self.assertEqual(manifest["entrypoints"]["linux-arm"]["path"], "addon-node.sh")
        for rid in ["linux-x64", "linux-arm64"]:
            self.assertEqual(manifest["entrypoints"][rid]["path"], "addon.sh")
        self.assertEqual(manifest["entrypoints"]["win-x64"]["path"], "addon.bat")
        for setting in manifest["settings"]:
            self.assertEqual(set(setting["label"]), CULTURES)
        self.assertEqual(set(manifest["name"]), CULTURES)
        self.assertEqual(set(manifest["summary"]), CULTURES)
        batch = (PACKAGE / "addon.bat").read_bytes()
        self.assertNotIn(b"\n", batch.replace(b"\r\n", b""))
