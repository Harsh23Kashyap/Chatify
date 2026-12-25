"""One model id across the gallery, so an id the host key cannot serve fails a test."""
import pathlib
import unittest

import yaml

from chatify import gallery

GALLERY_MODEL = 'gpt-4o-mini'
ROOT = pathlib.Path(__file__).resolve().parents[1]


class OneModelId(unittest.TestCase):
    def test_every_gallery_app_names_the_same_model(self):
        loaded = gallery.load(str(ROOT / 'apps/gallery.yaml'))
        ids = {}
        for app in loaded['apps']:
            cfg = app.get('cfg')
            if not cfg or cfg['provider']['type'] != 'openai':
                continue
            ids[app['slug']] = cfg['provider']['model']
        self.assertTrue(ids, 'the gallery must have at least one app on the host key')
        self.assertEqual(set(ids.values()), {GALLERY_MODEL}, ids)

    def test_no_app_file_names_another_openai_model(self):
        others = {}
        for path in sorted((ROOT / 'apps').glob('*/app.yaml')):
            cfg = yaml.safe_load(path.read_text()) or {}
            provider = cfg.get('provider') or {}
            if provider.get('type') != 'openai':
                continue  # a local or demo app is not on the host key
            if provider.get('model') != GALLERY_MODEL:
                others[str(path.relative_to(ROOT))] = provider.get('model')
        self.assertEqual(others, {}, 'these apps name a model the host key may not serve')

    def test_a_new_gallery_app_with_another_id_fails_this_check(self):
        # The check has to bite: point one gallery app at a different id and confirm the
        # same comparison rejects it.
        loaded = gallery.load(str(ROOT / 'apps/gallery.yaml'))
        ids = {}
        for app in loaded['apps']:
            cfg = app.get('cfg')
            if not cfg or cfg['provider']['type'] != 'openai':
                continue
            ids[app['slug']] = cfg['provider']['model']
        ids['paper-trail'] = 'gpt-6-luna'
        self.assertNotEqual(set(ids.values()), {GALLERY_MODEL})


if __name__ == '__main__':
    unittest.main()
