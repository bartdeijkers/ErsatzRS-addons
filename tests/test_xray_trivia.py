"""Exercise the standalone producer as a bounded check/pages subprocess."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


PACKAGE = Path(__file__).resolve().parents[1] / "addons" / "org.ersatzrs.addon.xray-trivia"
START = "2026-10-25T00:30:00Z"
STOP = "2026-10-25T01:30:00Z"


def channel(channel_id, media_id, name):
    identity = {"playout_id": 1, "first_item_id": channel_id}
    programme = {"identity": identity, "start": START, "stop": STOP, "title": name,
                 "custom_title": None, "sub_title": None, "description": None,
                 "segments": [{"item_id": channel_id, "media_item_id": media_id, "start": START,
                               "finish": STOP, "in_point_milliseconds": 0, "out_point_milliseconds": 3600000}]}
    return {"id": channel_id, "number": str(channel_id), "name": "Cinema", "programmes": [programme],
            "context": {"current": identity, "next": None, "continuing": None,
                        "later_today": [], "ambiguous": False}}


def guide(channels):
    return {"schema_version": 3, "generation": "synthetic-generation", "locale": "nl",
            "timezone": "Europe/Amsterdam", "captured_at": "2026-10-25T01:00:00Z",
            "window": {"start": "2026-10-24T22:00:00Z", "finish": "2026-10-27T23:00:00Z"},
            "page_layout": '[{"page":200}]', "channels": channels}


class XrayTriviaTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        self.index = self.root / "sidecar-index"
        self.index.mkdir()
        self.media = self.root / "media"
        self.media.mkdir()
        self.file = self.media / "Feature.xray.json"
        self.target = channel(16, 9007199254740993, "Episode")
        self.other = channel(5, 9007199254740992, "Other movie")
        self.index_paths([self.file])

    def index_paths(self, paths):
        (self.index / "9007199254740993.json").write_text(
            json.dumps({"schema_version": 1, "paths": list(map(str, paths))}), encoding="utf-8")

    def write_item(self, name):
        obj = {"schema_version": 1, "imdbId": "tt0000001", "castSource": "TMDB",
               "cast": [{"name": name, "role": "Pilot"}],
               "trivia": [{"text": "Safe fact", "isSpoiler": False}, {"text": "Hidden surprise"}]}
        for fact in obj["trivia"]:
            fact["source"] = "https://www.imdb.com/title/tt0000001/trivia/"
        obj["trivia"].append({"text": "Unverified note", "source": "https://www.imdb.com/title/tt0000002/"})
        self.file.write_text(json.dumps(obj), encoding="utf-8")

    def invoke(self, request=None, selected=None, runtime="node", op="pages", mode="legacy-index", supports=True):
        runner = shutil.which(runtime)
        if not runner:
            self.skipTest(f"{runtime} is unavailable")
        env = dict(os.environ)
        env.pop("ERSATZRS_ADDON_SETTING_CHANNEL_ID", None)
        env.pop("ERSATZRS_ADDON_SIDECAR_SUFFIXES", None)
        env["ERSATZRS_ADDON_SETTING_SIDECAR_SOURCE"] = mode
        if supports:
            env["ERSATZRS_ADDON_SIDECAR_SUFFIXES"] = ".xray.json"
        env["ERSATZRS_ADDON_DATA_DIR"] = str(self.root)
        if selected is not None:
            env["ERSATZRS_ADDON_SETTING_CHANNEL_ID"] = str(selected)
        if runtime == "deno":
            cmd = [runner, "run", "--quiet", f"--allow-read={self.root}",
                   "--allow-env=ERSATZRS_ADDON_DATA_DIR,ERSATZRS_ADDON_SETTING_CHANNEL_ID,ERSATZRS_ADDON_SETTING_SIDECAR_SOURCE,ERSATZRS_ADDON_SIDECAR_SUFFIXES",
                   str(PACKAGE / "libexec/pages.mts"), op]
        elif os.name == "nt":
            cmd = [os.environ.get("COMSPEC", "cmd.exe"), "/d", "/c", str(PACKAGE / "addon.bat"), op]
        else:
            cmd = ["sh", str(PACKAGE / "addon.sh"), op]
        return subprocess.run(cmd, env=env, input=json.dumps(request), text=True,
                              capture_output=True, encoding="utf-8", timeout=15)

    def result(self, *args, **kwargs):
        run = self.invoke(*args, **kwargs)
        self.assertEqual(run.returncode, 0, run.stderr)
        return json.loads(run.stdout)

    def test_pages_follow_the_current_sidecar_on_each_invocation(self):
        request = guide([self.other, self.target])
        self.write_item("Actor one")
        base = self.result(request, selected=16)
        self.assertEqual(base["service"]["initial_page"], 230)
        self.assertEqual(base["service"]["generation"], request["generation"])
        self.assertEqual({page["address"]["page"] for page in base["service"]["pages"]}, {230, 231})
        self.assertTrue(all(p["dynamic_fields"][0]["binding"] == "guide.channel-16" for p in base["authoring"]["pages"]))
        self.assertIn("Actor one", json.dumps(base))
        self.assertNotIn("Unverified note", json.dumps(base))
        self.assertNotIn("Other movie", json.dumps(base))
        self.write_item("Replacement")
        after = json.dumps(self.result(request, selected=16))
        self.assertIn("Replacement", after)
        self.assertNotIn("Actor one", after)
        for bad in (None, "6", "016"):
            run = self.invoke(request, selected=bad)
            self.assertNotEqual(run.returncode, 0)
            self.assertEqual(run.stdout, "")

    def test_absent_ambiguous_or_invalid_sidecars_do_not_reuse_previous_content(self):
        request = guide([self.target])
        self.assertIn("Geen castgegevens", json.dumps(self.result(request)))
        self.write_item("First actor")
        second = self.media / "Other cut.xray.json"
        self.index_paths([self.file, second])
        self.assertIn("First actor", json.dumps(self.result(request)))
        shutil.copyfile(self.file, second)
        self.assertIn("First actor", json.dumps(self.result(request)))
        second.write_text('{"schema_version":1,"cast":[]}', encoding="utf-8")
        self.assertNotIn("First actor", json.dumps(self.result(request)))
        second.write_bytes(b"\xff")
        self.assertNotIn("First actor", json.dumps(self.result(request)))
        self.index_paths([self.media / "Feature.mkv"])
        self.assertIn("Geen castgegevens", json.dumps(self.result(request)))

    def test_host_discovery_with_new_ids_and_conflicting_legacy_pointer(self):
        new_id = 9007199254740995
        request = guide([channel(27, new_id, "Same title")])
        self.write_item("Stale actor")
        stale = self.media / "Remake.xray.json"
        shutil.copyfile(self.file, stale)
        (self.index / f"{new_id}.json").write_text(json.dumps({"schema_version": 1, "paths": [str(stale)]}))
        self.write_item("Restored actor")
        current = {"channel_id": 27, "media_item_id": new_id, "paths": [str(self.file)]}
        def output(fields):
            return json.dumps(self.result(dict(request, **fields), mode="host"))
        text = output({"current_sidecars": current})
        self.assertIn("Restored actor", text)
        self.assertIn("Safe fact", text)
        self.assertNotIn("Stale actor", text)
        for fields in ({}, {"current_sidecars": dict(current, media_item_id=new_id-1)},
                       {"current_sidecars": dict(current, channel_id=28)},
                       {"current_sidecars": dict(current, paths=[str(self.file), str(stale)])}):
            self.assertIn("Geen castgegevens", output(fields))
        self.assertEqual(self.result(op="check", mode="host", supports=False)["status"], "unavailable")
        self.assertEqual(self.result(op="check", mode="host")["status"], "ready")

    def test_ready_and_deno_with_scoped_read_access(self):
        self.assertEqual(self.result(op="check")["status"], "ready")
        self.write_item("Actor")
        doc = self.result(guide([self.target]), runtime="deno")
        runs = [run for p in doc["service"]["pages"] for row in p["rows"] for run in row["runs"]]
        visible = " ".join(r["content"].get("text", "") for r in runs if not r["style"]["conceal"])
        concealed = " ".join(r["content"].get("text", "") for r in runs if r["style"]["conceal"])
        self.assertIn("Safe fact", visible)
        self.assertIn("REVEAL", visible)
        self.assertNotIn("Hidden surprise", visible)
        self.assertIn("Hidden surprise", concealed)

    def test_saved_tmdb_credits_preserve_existing_imdb_trivia(self):
        self.write_item("First")
        original = json.loads(self.file.read_bytes())
        original["cast"][0]["isSpoiler"] = True
        self.file.write_text(json.dumps(original), encoding="utf-8")
        credits = self.root / "credits.json"
        credits.write_text(json.dumps({"id": 505, "cast": [
            {"id": 1, "name": "Second", "character": "B", "order": 3},
            {"id": 8, "name": "First", "character": "A", "order": 0}]}), encoding="utf-8")
        cmd = [sys.executable, str(PACKAGE / "tools/import_tmdb_credits.py"), str(self.file), str(credits), "--tmdb-id"]
        subprocess.run(cmd + ["505"], check=True, capture_output=True)
        before = self.file.read_bytes()
        obj = json.loads(before)
        self.assertEqual([c["name"] for c in obj["cast"]], ["First", "Second"])
        self.assertTrue(obj["cast"][0]["isSpoiler"])
        self.assertEqual(obj["trivia"][0]["text"], "Safe fact")
        self.assertNotEqual(subprocess.run(cmd + ["999"], capture_output=True).returncode, 0)
        self.assertEqual(self.file.read_bytes(), before)
