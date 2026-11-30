"""Check explicit, file-specific Kodi imports without contacting a scraper."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


TOOL = Path(__file__).resolve().parents[1] / "addons/org.ersatzrs.addon.xray-trivia/tools/import_kodi_nfo.py"


class KodiNfoImportTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.media = Path(tmp.name) / "Feature.mkv"
        self.media.touch()

    def run_import(self, xml, *args):
        self.media.with_suffix(".nfo").write_bytes(xml.encode() if isinstance(xml, str) else xml)
        return subprocess.run([sys.executable, str(TOOL), str(self.media), *args],
                              capture_output=True, text=True, timeout=10)

    @property
    def sidecar(self):
        return self.media.with_suffix(".xray.json")

    def test_movie_preview_apply_and_idempotent_repeat(self):
        xml = """<movie><title>Feature</title><uniqueid type="imdb">tt0000001</uniqueid>
          <actor><order>3</order><name>Performer A</name></actor>
          <actor><order>0</order><name>Performer B</name><role>Pilot</role></actor>
          <plot>Plot detail</plot><tagline>A slogan</tagline></movie>"""
        self.assertEqual(self.run_import(xml).returncode, 0)
        self.assertFalse(self.sidecar.exists())
        self.assertEqual(self.run_import(xml, "--apply").returncode, 0)
        before = self.sidecar.read_bytes()
        self.assertEqual(json.loads(before), {"schema_version": 1, "imdbId": "tt0000001",
            "castSource": "Kodi NFO", "cast": [{"name": "Performer B", "role": "Pilot"}, {"name": "Performer A"}]})
        self.assertIn("No fields", self.run_import(xml, "--apply").stdout)
        self.assertEqual(self.sidecar.read_bytes(), before)

    def test_episode_ignores_parent_ids_and_keeps_editorial_spoiler_credits(self):
        self.media = self.media.rename(self.media.with_name("Show.S01E07.mp4"))
        prior = {"schema_version": 1, "castSource": "Edited cast",
                 "cast": [{"name":"A","role":"B","isSpoiler":True,"source":"Earlier source"}]}
        self.sidecar.write_text(json.dumps(prior), encoding="utf-8")
        xml = """<episodedetails><season>1</season><episode>7</episode><uniqueid type="imdb">tt0000002</uniqueid>
            <show><uniqueid type="imdb">tt0000015</uniqueid></show>
            <actor><name>Replacement</name></actor></episodedetails>"""
        self.assertEqual(self.run_import(xml, "--apply").returncode, 0)
        self.assertEqual(json.loads(self.sidecar.read_bytes()), {**prior, "imdbId": "tt0000002"})
        self.assertNotEqual(self.run_import(xml.replace("<episode>7", "<episode>8"), "--apply").returncode, 0)

    def test_preserves_verified_trivia_and_source_provenance(self):
        prior = {"schema_version": 1, "imdbId":"tt0000001", "trivia":[
            {"text":"Private test fact","isSpoiler":True,"source":"Earlier editorial source"}]}
        self.sidecar.write_text(json.dumps(prior), encoding="utf-8")
        self.assertEqual(self.run_import("<movie><actor><name>A</name></actor></movie>", "--apply").returncode, 0)
        result = json.loads(self.sidecar.read_bytes())
        self.assertEqual(result["trivia"], prior["trivia"])
        self.assertEqual(result["imdbId"], prior["imdbId"])
        self.assertEqual(result["cast"], [{"name":"A"}])

    def test_musicvideo_handles_repeated_artist_and_actor_without_invented_roles(self):
        xml = """<musicvideo><title>Song</title><artist>Band A</artist><artist>Artist B</artist>
                 <actor><name>Band A</name><role></role></actor><id>tt0000020</id>
                 <plot>A review</plot></musicvideo>"""
        self.assertEqual(self.run_import(xml, "--apply").returncode, 0)
        self.assertEqual(json.loads(self.sidecar.read_bytes())["cast"], [{"name":"Band A"},{"name":"Artist B"}])
        self.assertNotIn("imdbId", json.loads(self.sidecar.read_bytes()))

    def test_conflicts_invalid_sidecar_and_ambiguous_episodes_preserve_original_bytes(self):
        good = b'{"schema_version":1,"imdbId":"tt0000002","tmdbId":10}'
        imdb = '<uniqueid type="imdb">tt0000001</uniqueid>'
        for xml, raw in [
            ("<movie>" + imdb + "</movie>", good),
            ('<movie><uniqueid type="tmdb">11</uniqueid></movie>', good),
            ("<movie>"+imdb+'<uniqueid type="imdb">tt0000002</uniqueid></movie>', good),
            ("<episodedetails/><episodedetails/>", good),
            ("<episodedetails><episode>1</episode><episode>2</episode></episodedetails>", good),
            ("<movie/>", b'{"schema_version":1,"cast":[],"cast":[]}'),
            ("<movie/>", b'{"schema_version":1,"cast":[{"role":"Pilot"}]}'),
            ("<movie/>", b'{"schema_version":9}'),
            ('<!DOCTYPE movie [<!ENTITY person "fake">]><movie><actor><name>&person;</name></actor></movie>'.encode("utf-16"),good),
        ]:
            with self.subTest(xml=xml):
                self.sidecar.write_bytes(raw)
                self.assertNotEqual(self.run_import(xml, "--apply").returncode, 0)
                self.assertEqual(self.sidecar.read_bytes(), raw)
        self.media = self.media.rename(self.media.with_name("Show.S01E01E02.mkv"))
        self.assertNotEqual(self.run_import("<episodedetails><actor><name>A</name></actor></episodedetails>", "--apply").returncode, 0)
        self.assertFalse(self.sidecar.exists())
