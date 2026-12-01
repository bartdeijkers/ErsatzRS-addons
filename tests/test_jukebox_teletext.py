"""Public jukebox catalogue to ordinary Level 1 teletext pages."""
import json
import os
from pathlib import Path
import subprocess
import unittest

ADDON = Path(__file__).resolve().parents[1] / "addons/org.ersatzrs.addon.jukebox-teletext"


def invoke(operation, catalog, start=300):
    data = {"schema_version": 3, "generation": "jukebox-test", "locale": "nl",
            "jukebox_catalog": catalog}
    command = [str(ADDON / "addon.sh"), operation]
    if os.name == "nt":
        command = [os.environ["COMSPEC"], "/d", "/c", str(ADDON / "addon.bat"), operation]
    return subprocess.run(command, input=json.dumps(data).encode(), capture_output=True,
                          env={**os.environ, "ERSATZRS_ADDON_SETTING_PAGE_START": str(start)},
                          timeout=15, check=False)


def clip(n):
    return {"code": f"{n:03}", "title": f"Track {n}", "artist": "Performer"}


class JukeboxTeletextTests(unittest.TestCase):
    def test_exact_codes_and_navigation_for_full_repertoire(self):
        result = invoke("pages", {"title": "Café", "entries": [clip(n) for n in range(1, 1000)]}, 850)
        self.assertEqual(result.returncode, 0, result.stderr)
        output = json.loads(result.stdout)
        service = output["service"]
        self.assertEqual((output["schema_version"], service["generation"], service["initial_page"]),
                         (3, "jukebox-test", 850))
        pages = service["pages"]
        self.assertEqual([p["address"]["page"] for p in pages], list(range(850, 900)))
        codes = [row["runs"][0]["content"]["text"][:3] for page in pages
                 for row in page["rows"] if 3 <= row["row"] <= 22]
        self.assertEqual(codes, [f"{n:03}" for n in range(1, 1000)])
        self.assertEqual(pages[0]["rows"][0]["runs"][0]["content"]["text"], "Cafe")
        self.assertIn({"role": "green", "target": pages[1]["address"]}, pages[0]["navigation"])
        self.assertIn({"role": "red", "target": pages[-2]["address"]}, pages[-1]["navigation"])
        self.assertEqual([p["page"] for p in output["authoring"]["pages"]],
                         [p["address"] for p in pages])

    def test_empty_or_offline_has_a_readable_page(self):
        for catalog in (None, {"title": "Jukebox", "entries": []}):
            with self.subTest(catalog=catalog):
                result = invoke("pages", catalog)
                self.assertEqual(result.returncode, 0, result.stderr)
                page, = json.loads(result.stdout)["service"]["pages"]
                self.assertEqual(page["address"], {"page": 300, "subcode": 0})
                self.assertIn("Geen clips beschikbaar", result.stdout.decode())

    def test_health_and_invalid_inputs(self):
        self.assertEqual(json.loads(invoke("check", None).stdout)["status"], "ready")
        for catalog, start in (({"title": "Edition", "entries": [clip(1), clip(1)]}, 300),
                               (None, 851), ({"title": "Edition", "entries": [clip(0)]}, 300)):
            result = invoke("pages", catalog, start)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(result.stdout, b"")


if __name__ == "__main__":
    unittest.main()
