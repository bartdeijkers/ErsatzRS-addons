import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import tomllib
import unittest
import zipfile


ROOT = Path(__file__).resolve().parents[1]
PACKAGE = "org.ersatzrs.addon.video-jukebox"
ADDON = ROOT / "addons" / PACKAGE


def invoke(operation, request=None, addon=ADDON, env=None):
    if os.name == "nt":
        command = [os.environ["COMSPEC"], "/d", "/c", str(addon / "addon.bat"), operation]
    else:
        command = [str(addon / "addon.sh"), operation]
    return subprocess.run(command, input=json.dumps(request), encoding="utf-8",
                          capture_output=True, timeout=10, env={**os.environ, **(env or {})})


def catalog(*ids):
    return [{"media_item_id": item, "title": f"Clip {n}", "artist": "Artist", "duration_ms": 12000}
            for n, item in enumerate(ids)]


def entry(code, item):
    return {"code": code, "media_item_id": item}


class VideoJukeboxTests(unittest.TestCase):
    def test_installs_editable_graphics_and_shared_public_url_setting(self):
        manifest = tomllib.loads((ADDON / "addon.toml").read_text())
        self.assertEqual(manifest["manifest_version"], 7)
        graphics = manifest["jukebox_graphics"]
        self.assertEqual(set(graphics), {"ticker", "cards", "pages", "request", "qr"})
        line = next(line for line in graphics["request"]["template"].splitlines() if line.startswith("; JukeboxRequest: "))
        alert = json.loads(line.removeprefix("; JukeboxRequest: "))
        self.assertEqual([(stage["duration_ms"], stage["text"]) for stage in alert["stages"]],
                         [(1000, ""), (5000, "{{ Code }}"), (1000, "bedankt!"), (1000, "")])
        self.assertEqual(sum(stage["duration_ms"] for stage in alert["stages"]), alert["duration_ms"])
        self.assertIn("{{ JukeboxQrDark }}", graphics["qr"]["template"])
        self.assertNotIn("http", graphics["qr"]["template"])
        self.assertTrue(any(s["key"] == "PUBLIC_BASE_URL" for s in manifest["settings"]))
        for key in ["cards", "pages", "ticker"]:
            self.assertIn("{{ JukeboxCrawl }}", graphics[key]["template"])

    def test_alternating_corner_presets_use_complementary_clock_windows(self):
        folder = ADDON / "graphics"
        qr = (folder / "alternating-qr.yml").read_text(encoding="utf-8")
        logo = (folder / "station-logo.yml").read_text(encoding="utf-8")
        self.assertIn("opacity_expression: time_of_day_seconds % 30 >= 15\n", qr)
        self.assertIn("opacity_expression: time_of_day_seconds % 30 < 15\n", logo)
        for name in ("request-qr.yml", "alternating-qr.yml"):
            preset = (folder / name).read_text(encoding="utf-8")
            self.assertIn("image: 'qr:{{ JukeboxRequestUrl }}'", preset)
            self.assertIn("location: TopRight", preset)
            self.assertNotIn("Dialogue:", preset)
        self.assertNotIn("opacity_expression", (folder / "request-qr.yml").read_text())
        self.assertIn("{{ JukeboxLogoPath }}", logo)

    def test_refresh_preserves_survivors_and_reuses_lowest_free_code(self):
        old = [entry("001", 7), entry("002", 9223372036854775807), entry("010", 20)]
        result = invoke("viewer", {"collection_id": 1, "catalog": catalog(30, 20, 9223372036854775807),
                                   "previous": old}, env={"ERSATZRS_ADDON_SETTING_TITLE": "Muziek",
                                                         "ERSATZRS_ADDON_SETTING_PROMPT": "Kies drie cijfers."})
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), {"title": "Muziek", "prompt": "Kies drie cijfers.",
                         "entries": [entry("001", 30), entry("002", 9223372036854775807), entry("010", 20)]})

    def test_full_catalogue_preserves_assignments(self):
        result = invoke("viewer", {"collection_id": 1, "catalog": catalog(*range(1, 1000)),
                                   "previous": [entry("001", 999)]})
        self.assertEqual(result.returncode, 0, result.stderr)
        entries = json.loads(result.stdout)["entries"]
        self.assertEqual(entries, [entry("001", 999)] + [entry(f"{i+1:03}", i) for i in range(1, 999)])

    def test_refresh_respects_physical_pockets(self):
        request = {"collection_id": 1, "catalog": catalog(9, 20, 7, 12),
                   "previous": [entry("002", 20), entry("004", 30)],
                   "islands": [{"name": "Singles", "first": 1, "last": 2},
                               {"name": "Archive", "first": 4, "last": 4}]}
        result = invoke("viewer", request)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["entries"],
                         [entry("002", 20), entry("003", 9), entry("005", 7), entry("006", 12)])
        failed = invoke("viewer", {**request, "islands": [{"name": "Main", "first": 1, "last": 998}]})
        self.assertNotEqual(failed.returncode, 0)
        self.assertEqual(failed.stdout, "")
        self.assertIn("unreserved", json.loads(failed.stderr)["message"])
        invalid = invoke("viewer", {**request, "islands": [{"name": "Bad", "first": 0, "last": 2}]})
        self.assertNotEqual(invalid.returncode, 0)
        self.assertEqual(invalid.stdout, "")

    def test_invalid_prior_bindings_or_ids_fail_without_partial_output(self):
        for previous in [[entry("001", 1), entry("001", 2)], [entry("001", 1), entry("005", 1)],
                         [entry("000", 1)], [entry("12", 1)], [entry("123", "10")]]:
            with self.subTest(previous=previous):
                result = invoke("viewer", {"collection_id": 1, "catalog": catalog(1, 2), "previous": previous})
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stdout, "")
                self.assertEqual(json.loads(result.stderr)["code"], "invalid-jukebox-request")

    def test_bounds_and_empty_collection(self):
        request = {"collection_id": 1, "catalog": [], "previous": []}
        result = invoke("viewer", request)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["entries"], [])
        self.assertNotEqual(invoke("viewer", {**request, "collection_id": 2**63}).returncode, 0)
        self.assertNotEqual(invoke("viewer", {**request, "padding": "x" * (4 << 20)}).returncode, 0)
        self.assertNotEqual(invoke("check", env={"ERSATZRS_ADDON_SETTING_TITLE": "a" * 81}).returncode, 0)

    def test_bundle_runs_both_declared_operations(self):
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / "ErsatzRS-addons.zip"
            subprocess.run([sys.executable, ROOT / "tools/build_repository_bundle.py",
                            "--output", archive], check=True, capture_output=True)
            with zipfile.ZipFile(archive) as bundled:
                for name in ("addon.sh", "addon.bat", "addon.toml", "libexec/viewer.mjs",
                             "graphics/song-title.yml", "graphics/station-logo.yml",
                             "graphics/alternating-qr.yml", "graphics/request-qr.yml"):
                    info = bundled.getinfo(f"addons/{PACKAGE}/{name}")
                    bundled.extract(info, tmp)
                    if name == "addon.sh":
                        self.assertTrue((info.external_attr >> 16) & 0o111)
                        (Path(tmp) / info.filename).chmod(info.external_attr >> 16)
            extracted = Path(tmp) / "addons" / PACKAGE
            check = invoke("check", addon=extracted)
            self.assertEqual(check.returncode, 0, check.stderr)
            self.assertEqual(json.loads(check.stdout)["status"], "ready")
            result = invoke("viewer", {"collection_id": 3, "catalog": catalog(47), "previous": []}, extracted)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout)["entries"], [entry("001", 47)])
