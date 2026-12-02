"""Metadata parity across normalized yt-dlp mapping paths; no network calls."""
import json
import os
import pathlib
import shutil
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
LIBEXEC = ROOT / 'addons' / 'org.ersatzrs.addon.yt-dlp' / 'libexec'


@unittest.skipUnless(shutil.which('deno'), 'Deno is required')
class MetadataTests(unittest.TestCase):
    def map(self, script, document, *, preload=None):
        result = subprocess.run(
            ['deno', 'run', '--quiet', '--allow-env',
             *(['--preload', str(preload)] if preload else []), str(LIBEXEC / script)],
            input=json.dumps(document), text=True, capture_output=True, check=True,
            env={**os.environ, 'ERSATZRS_MEDIA_LIST_URL': 'https://media.example.test/list'},
        )
        return [json.loads(line) for line in result.stdout.splitlines()]

    def test_list_and_episode_preserve_source_metadata(self):
        video = dict(id='fixture', title='Episode', description='Full plot\nSecond paragraph',
                     webpage_url='https://media.example.test/video', upload_date='20260916',
                     language='en', channel='Fixture channel', categories=['Documentary'],
                     tags=['history'], age_limit=12)
        rows = self.map('media-list.ts', dict(title='Show', channel='Fixture channel',
                                             categories=['Education'], language='en', entries=[video]))
        metadata = rows[1]['metadata']
        self.assertEqual(metadata['plot'], video['description'])
        self.assertEqual(metadata['release_date'], '2026-09-16')
        self.assertEqual(metadata['genres'], ['Documentary'])
        self.assertEqual(metadata['languages'], ['en'])
        self.assertEqual(metadata['tags'], ['history'])
        self.assertEqual(metadata['studios'], ['Fixture channel'])
        self.assertEqual(metadata['content_ratings'], ['age:12'])
        self.assertEqual(rows[0]['metadata']['studios'], ['Fixture channel'])
        self.assertEqual(rows[0]['metadata']['genres'], ['Education'])

    def test_list_and_item_use_best_thumbnail_with_reported_dimensions(self):
        hq = 'https://i.ytimg.com/vi/fixture0001/hqdefault.jpg'
        maxres = 'https://i.ytimg.com/vi_webp/fixture0001/maxresdefault.webp'
        for extra, expected in [({}, hq), ({'width': 1280, 'height': 720}, maxres)]:
            with self.subTest(maxres_dimensions=extra):
                video = dict(id='fixture0001', title='Episode',
                             webpage_url='https://www.youtube.com/watch?v=fixture0001',
                             thumbnail=maxres, thumbnails=[
                                 dict(url=hq, width=480, height=360),
                                 dict(url=maxres, **extra),
                             ])
                row = self.map('media-list.ts', dict(title='Show', entries=[video]))[1]
                self.assertEqual(row['additional_image_urls'], [expected])
                self.assertEqual(row['metadata']['artwork'][0]['url'], expected)
                item = self.map('item-metadata.ts', video)[0]
                self.assertEqual(item['thumbnail_url'], expected)

    def test_item_and_single_video_list_probe_each_thumbnail_once(self):
        hq = 'https://i.ytimg.com/vi/fixture0001/hqdefault.jpg'
        maxres = 'https://i.ytimg.com/vi_webp/fixture0001/maxresdefault.webp'
        video = dict(id='fixture0001', title='Single video',
                     webpage_url='https://www.youtube.com/watch?v=fixture0001',
                     thumbnail=maxres, thumbnails=[dict(url=hq), dict(url=maxres)])
        with tempfile.TemporaryDirectory() as directory:
            probe = pathlib.Path(directory) / 'thumbnail-responses.ts'
            for existing in [hq, maxres, None]:
                with self.subTest(existing=existing):
                    # Only this URL responds with an image. Deno has no network permission.
                    probe.write_text(
                        f'const existing = {json.dumps(existing)};\n'
                        'globalThis.fetch = async (url, init) => {\n'
                        '  console.log(JSON.stringify({probe: String(url)}));\n'
                        '  const found = init?.method === "HEAD" && String(url) === existing;\n'
                        '  return new Response(null, {status: found ? 200 : 404,\n'
                        '    headers: {"content-type": "image/jpeg"}});\n'
                        '};\n',
                        encoding='utf-8',
                    )
                    item = self.map('item-metadata.ts', video, preload=probe)[-1]
                    self.assertEqual(item['thumbnail_url'], existing)

                    output = self.map('media-list.ts', video, preload=probe)
                    album, episode = [row for row in output if 'record_type' in row]
                    urls = [existing] if existing else []
                    self.assertEqual(episode['additional_image_urls'], urls)
                    for row, role in [(album, 'fanart'), (episode, 'thumb')]:
                        self.assertEqual(row['metadata']['artwork'],
                                         [dict(url=url, role=role) for url in urls])
                    attempts = [row['probe'] for row in output if 'probe' in row]
                    self.assertEqual(attempts[0], maxres)
                    self.assertEqual(len(attempts), len(set(attempts)))
                    if existing:
                        self.assertEqual(attempts[-1], existing)

    def test_age_zero_is_not_missing_or_a_national_rating(self):
        for value, expected in [(0, 'age:0'), (18, 'age:18'), (None, None),
                                (-1, None), (2.5, None), ('18', None), (True, None)]:
            with self.subTest(value=value):
                row = self.map('item-metadata.ts', dict(id='fixture', age_limit=value))[0]
                self.assertEqual(row['content_rating'], expected)

    def test_uploader_is_studio_fallback_and_absent_age_stays_absent(self):
        rows = self.map('media-list.ts', dict(title='Show', entries=[dict(
            id='fixture', title='Episode', webpage_url='https://media.example.test/video',
            uploader='Fixture uploader')]))
        self.assertEqual(rows[1]['metadata']['studios'], ['Fixture uploader'])
        self.assertEqual(rows[1]['metadata']['content_ratings'], [])


if __name__ == '__main__':
    unittest.main()
