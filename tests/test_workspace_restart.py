import os, shutil, tempfile, unittest
from pathlib import Path
import yaml
from chatify.nerdload import NerdLoader

ROOT = Path(__file__).resolve().parents[1]


class WorkspaceRestartTests(unittest.TestCase):
    """A restart leaves the folder on disk. The loader must list it, and start it again."""

    def test_a_workspace_on_disk_is_listed_after_a_restart_and_can_be_started(self):
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d) / 'nerds' / 'nerd-test1'
            folder.mkdir(parents=True)
            cfg = yaml.safe_load((ROOT / 'apps/minimal/app.yaml').read_text())
            cfg['provider'] = {'type': 'mock'}
            (folder / 'app.yaml').write_text(yaml.safe_dump(cfg, sort_keys=False))
            shutil.copytree(ROOT / 'apps/minimal/docs', folder / 'docs')

            # A fresh loader is exactly what a restart produces: it scans the disk.
            loader = NerdLoader(d)
            rows = loader.list()
            self.assertEqual([r['id'] for r in rows], ['nerd-test1'], 'the folder is listed after a restart')
            self.assertFalse(rows[0]['running'], 'a listed workspace is not claimed to be running')
            self.assertEqual(rows[0]['url'], '', 'a stopped workspace has no url to open')

            import json, time, urllib.request
            t0 = time.monotonic()
            started = loader.start('nerd-test1')
            elapsed = time.monotonic() - t0
            proc = loader.workspaces['nerd-test1']['process']
            self.assertIsNotNone(proc, 'starting spawns a process')
            self.assertIsNone(proc.poll(), 'the process is alive after start')
            with urllib.request.urlopen(started['url'].rstrip('/') + '/api/health', timeout=3) as r:
                self.assertEqual(json.loads(r.read()).get('ok'), True, 'the started workspace answers its health check')
            self.assertTrue(started.get('url'), 'starting returns a url to open')
            after = loader.list()[0]
            self.assertTrue(after['running'], 'the workspace is running after start')
            self.assertTrue(after['url'].startswith('/nerd-test1/') or after['url'].startswith('http://127.0.0.1:'), after['url'])
            self.assertLess(elapsed, 60, 'start waits for readiness, not forever')
            loader.stop('nerd-test1')
            self.assertIsNotNone(proc.poll(), 'stop ends the process')


if __name__ == '__main__':
    unittest.main()
