import io, os, tempfile, unittest, zipfile
import yaml
from chatify import editstate, portable, schema


class ProviderTimeoutExportTests(unittest.TestCase):
    def test_timeout_saved_through_the_app_file_reaches_the_export(self):
        # Apply writes the timeout into the app file; the export serialises that file.
        # This pins the second half of the finding: the ZIP must carry the saved value.
        with tempfile.TemporaryDirectory() as d:
            cfg = schema.validate({'sources': [], 'server': {'public': True},
                                   'storage': {'path': os.path.join(d, 'store.db')}})
            cfg['_dir'] = d
            cfg['_path'] = os.path.join(d, 'app.yaml')
            with open(cfg['_path'], 'w') as f:
                yaml.safe_dump({k: v for k, v in cfg.items() if k in schema.DEFAULTS}, f, sort_keys=False)
            next_cfg = {k: v for k, v in cfg.items() if k in schema.DEFAULTS}
            next_cfg['provider'] = dict(next_cfg.get('provider') or {})
            next_cfg['provider']['timeout'] = 121
            editstate.save_config(cfg, next_cfg, editstate.revision(cfg))
            # The export serialises the running app file, so read it back the way a
            # restarted workspace would before bundling.
            with open(cfg['_path']) as f:
                reloaded = schema.validate(yaml.safe_load(f))
            reloaded['_dir'] = d
            data, _ = portable.bundle(reloaded)
            app = yaml.safe_load(zipfile.ZipFile(io.BytesIO(data)).read('app.yaml'))
            self.assertEqual(app['provider']['timeout'], 121)


if __name__ == '__main__':
    unittest.main()
