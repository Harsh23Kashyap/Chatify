"""A visitor session may build its own app; the shared app stays read-only.

Covers the reopened builder on the shared demo: visitor-owned drafts and
workspaces, no shared-configuration write, no key material, and no way for one
visitor to read another visitor's build state.
"""
import json, os, tempfile, threading, unittest, urllib.request, urllib.error
from http.server import ThreadingHTTPServer
from unittest.mock import patch
from chatify import schema
from chatify.store import Store
from chatify.pipeline import Engine
from chatify.server import make_handler

YAML = 'app: {title: Visitor fixture}\nauth: {mode: none}\nsources: []\n'


class VisitorBuild(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.cfg = schema.validate({'sources': [], 'server': {'public': True}, 'storage': {'path': self.tmp.name + '/store.db'}})
        self.cfg['_dir'] = self.tmp.name
        self.cfg['_shared_gallery_builtin'] = True
        self.store = Store(self.cfg['storage']['path'])
        self.engine = Engine(self.cfg, self.store)
        self.server = ThreadingHTTPServer(('127.0.0.1', 0), make_handler(self.cfg, self.engine))
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.root = 'http://127.0.0.1:' + str(self.server.server_port)

    def tearDown(self):
        self.server.shutdown(); self.server.server_close(); self.tmp.cleanup()

    def call(self, path, body=None, cookie='a' * 32, method=None):
        h = {'Content-Type': 'application/json', 'X-Forwarded-For': '127.0.0.1'}
        if cookie:
            h['Cookie'] = 'cc_visitor=' + cookie
        q = urllib.request.Request(self.root + path, data=None if body is None else json.dumps(body).encode(), headers=h, method=method)
        try:
            with urllib.request.urlopen(q) as r:
                return r.status, r.read()
        except urllib.error.HTTPError as r:
            return r.code, r.read()

    def test_visitor_session_can_open_the_builder_page(self):
        status, body = self.call('/build.html')
        self.assertEqual(status, 200)
        self.assertIn(b'Build with AI', body)
        self.assertIn(b'id="buildBrief"', body)

    def test_visitor_session_reads_settings_without_edit_rights(self):
        status, body = self.call('/api/settings')
        self.assertEqual(status, 200)
        view = json.loads(body)
        self.assertFalse(view['can_edit'])
        self.assertTrue(view['can_build'])
        self.assertEqual(set(view['settings']), {'provider', 'model', 'base_url', 'temperature', 'max_output_tokens', 'top_k', 'query_rewrite'})

    def test_settings_write_stays_denied_with_a_valid_session(self):
        status, _ = self.call('/api/settings', {'settings': {'model': 'attacker-choice'}}, cookie='a' * 32)
        self.assertEqual(status, 403)
        self.assertEqual(self.cfg['provider']['model'], schema.validate({})['provider']['model'])

    def test_visitor_can_save_and_reopen_a_draft(self):
        status, body = self.call('/api/settings/build/draft', {'yaml': YAML, 'title': 'Visitor A app'})
        self.assertEqual(status, 200)
        ident = json.loads(body)['id']
        listed = json.loads(self.call('/api/settings/build/drafts')[1])['drafts']
        self.assertEqual([d['id'] for d in listed], [ident])
        status, body = self.call('/api/settings/build/draft?id=' + ident)
        self.assertEqual(status, 200)
        self.assertIn('Visitor fixture', json.loads(body)['yaml'])

    def test_second_visitor_cannot_list_or_open_the_first_visitors_draft(self):
        ident = json.loads(self.call('/api/settings/build/draft', {'yaml': YAML, 'title': 'A private build'})[1])['id']
        self.assertEqual(json.loads(self.call('/api/settings/build/drafts', cookie='b' * 32)[1])['drafts'], [])
        status, body = self.call('/api/settings/build/draft?id=' + ident, cookie='b' * 32)
        self.assertNotEqual(status, 200)
        self.assertNotIn('Visitor fixture', body.decode())

    def test_build_endpoints_need_a_visitor_session(self):
        for cookie in (None, 'not-a-visitor', '../escape'):
            for path, body in (('/api/settings/build/drafts', None), ('/api/settings/build/draft', {'yaml': YAML})):
                with self.subTest(cookie=cookie, path=path):
                    self.assertEqual(self.call(path, body, cookie=cookie)[0], 403)

    def test_take_home_live_and_expired_workspace(self):
        import base64, io, zipfile
        from pathlib import Path
        from chatify import nerdload, portable
        from chatify.builddrafts import BuildDrafts

        owner = 'visitor:' + 'a' * 32
        loader = self.engine.nerd_loader
        self.addCleanup(loader.close)
        cfg = schema.validate({'app': {'title': 'Travel guide'}, 'sources': [
            {'id': 'notes', 'type': 'local_files', 'path': 'docs'}]})
        cfg['_dir'] = self.tmp.name
        draft, _ = portable.bundle(cfg, include_docs=False)
        review = loader.review('built.zip', base64.b64encode(draft).decode())
        with patch.object(nerdload, 'GALLERY_CHILDREN', {}):
            launched = loader.load(review['token'], owner=owner, launch_draft=draft)
            root = Path(launched['workspace'])
            (root / 'assets/source-1/guide.md').write_text('Only my evidence')
            data = root / 'data'
            (data / 'secrets.json').write_text('PRIVATE_VALUE')
            (data / 'theme.json').write_text(json.dumps({'txt_title': 'Latest look'}))
            (data / 'catalog.json').write_text(json.dumps({'types': ['arxiv']}))
            (data / 'websource.json').write_text(json.dumps({'on': True, 'providers': ['brave']}))
            (data / 'prompts.json').write_text(json.dumps({'text': {'answer': 'Latest prompt'}}))
            drafts = BuildDrafts(data)
            ident = drafts.put(owner, YAML)['id']
            drafts.put('visitor:' + 'b' * 32, YAML.replace('Visitor fixture', 'PRIVATE_VALUE'))
            endpoint = '/api/settings/build/take-home'
            body = {'id': launched['id']}
            child = 'http://127.0.0.1:%d' % nerdload.GALLERY_CHILDREN[launched['id']]['port']
            headers = {'Cookie': 'cc_visitor=' + 'a' * 32, 'Content-Type': 'application/json'}
            with urllib.request.urlopen(urllib.request.Request(child + '/api/config', headers=headers)) as response:
                self.assertTrue(json.load(response)['generated_workspace'])
            with urllib.request.urlopen(urllib.request.Request(child + endpoint, data=b'{}', headers=headers)) as response:
                self.assertTrue(zipfile.is_zipfile(io.BytesIO(response.read())))
            for cookie in ('b' * 32, None):
                for path in (endpoint, '/api/settings/build/restart'):
                    self.assertNotEqual(self.call(path, body, cookie=cookie)[0], 200)
            self.assertNotEqual(self.call(endpoint, {})[0], 200)
            status, live = self.call(endpoint, body)
            self.assertEqual(status, 200)
            import yaml
            with zipfile.ZipFile(io.BytesIO(live)) as z:
                self.assertNotEqual(yaml.safe_load(z.read('app.yaml'))['server']['port'],
                                    nerdload.GALLERY_CHILDREN[launched['id']]['port'])
            loader.stop(launched['id'], owner)
            status, payload = self.call(endpoint, body)
            self.assertEqual(status, 200, payload[:180])
        with zipfile.ZipFile(io.BytesIO(payload)) as z:
            self.assertIn('drafts/' + ident + '.yaml', z.namelist())
            self.assertNotIn(b'PRIVATE_VALUE', b''.join(z.read(n) for n in z.namelist()))
            self.assertIn(b'python -m chatify run app.yaml', z.read('README.txt'))
            self.assertIn(b'Keys, accounts', z.read('README.txt'))
        local = nerdload.NerdLoader(Path(self.tmp.name) / 'local')
        self.addCleanup(local.close)
        review = local.review('home.zip', base64.b64encode(payload).decode())
        self.assertEqual(review['imported_key_count'], 0)
        copy = Path(local.load(review['token'])['workspace'])
        sources = schema.load(str(copy / 'app.yaml'))['sources']
        self.assertEqual([s['type'] for s in sources], ['local_files', 'web_search', 'arxiv'])
        self.assertEqual(sources[1]['providers'], ['brave'])
        self.assertEqual((copy / 'assets/source-1/guide.md').read_text(), 'Only my evidence')
        self.assertEqual(json.loads((copy / 'data/prompts.json').read_text())['text']['answer'], 'Latest prompt')
        self.assertEqual(json.loads((copy / 'data/theme.json').read_text())['txt_title'], 'Latest look')

    def test_key_writes_are_denied_with_a_valid_session(self):
        for path, body in (('/api/provider/key', {'provider': 'openai', 'key': 'sk-not-real'}),
                           ('/api/catalog/key', {'id': 'openalex', 'key': 'not-real'}),
                           ('/api/websearch/key', {'provider': 'tavily', 'key': 'not-real'}),
                           ('/api/codegen/infer', {'brief': 'x', 'save_key': True, 'key': 'not-real'})):
            with self.subTest(path=path):
                self.assertEqual(self.call(path, body)[0], 403)

    def test_shared_prompt_and_configuration_writes_are_denied(self):
        for path, body in (('/api/prompts/save', {'key': 'answer', 'text': 'changed', 'on': True}),
                           ('/api/configuration-state', {'config': {}, 'revision': ''}),
                           ('/api/theme', {'theme': {'mode': 'dark'}}),
                           ('/api/source-credentials', {'openalex': 'not-real'})):
            with self.subTest(path=path):
                self.assertEqual(self.call(path, body)[0], 403)

    def test_provider_status_names_only_the_hosted_model_and_no_key(self):
        status, body = self.call('/api/provider/status')
        self.assertEqual(status, 200)
        view = json.loads(body)
        self.assertEqual(list(view['keys']), [self.cfg['provider']['type']])
        self.assertNotIn('sk-', body.decode())

    def test_config_response_carries_no_key_material(self):
        status, body = self.call('/api/config')
        self.assertEqual(status, 200)
        view = json.loads(body)
        self.assertTrue(view['configuration_readonly'])
        self.assertTrue(view['can_build'])
        self.assertNotIn('key_present', view['provider'])
        self.assertNotIn('api_key', json.dumps(view))

    def test_helper_drafts_land_in_the_visitors_own_folder(self):
        status, _ = self.call('/api/codegen/draft', {'kind': 'search', 'brief': 'A search helper', 'code': 'def fetch(q):\n    return []\n'})
        self.assertEqual(status, 200)
        shared = os.path.join(self.cfg['_dir'], 'code-drafts.json')
        self.assertFalse(os.path.exists(shared), 'helper draft must not land in shared app state')
        visitor_root = os.path.join(self.cfg['_dir'], 'visitors')
        written = [os.path.join(d, f) for d, _, fs in os.walk(visitor_root) for f in fs]
        self.assertTrue(any(f.endswith('code-drafts.json') for f in written), written)

    def test_launch_without_a_reviewed_ticket_starts_nothing(self):
        with patch.object(self.engine.nerd_loader, 'load', side_effect=AssertionError('must not launch')) as load:
            status, body = self.call('/api/settings/build/launch', {'ticket': 'forged'})
        self.assertNotEqual(status, 200)
        load.assert_not_called()

    def test_build_method_matrix_keeps_writes_to_post(self):
        from chatify import shared_access
        for path in shared_access.BUILD_POSTS:
            self.assertFalse(shared_access.allowed(path, 'DELETE'))
            self.assertFalse(shared_access.allowed(path, 'PUT'))
        self.assertTrue(shared_access.allowed('/api/settings/build/drafts', 'GET'))
        self.assertFalse(shared_access.allowed('/api/provider/key', 'POST'))
        self.assertFalse(shared_access.allowed('/api/settings', 'POST'))
        self.assertTrue(shared_access.needs_visitor('/api/settings/build/draft'))

    def test_public_guest_workspace_edits_need_the_launching_visitor(self):
        cfg = schema.validate({'sources': [], 'server': {'public': True}, 'storage': {'path': self.tmp.name + '/guest.db'}})
        cfg['_dir'] = self.tmp.name
        srv = ThreadingHTTPServer(('127.0.0.1', 0), make_handler(cfg, Engine(cfg, Store(cfg['storage']['path']))))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        root = 'http://127.0.0.1:' + str(srv.server_port)
        old = os.environ.get('CHATIFY_OWNER')
        os.environ['CHATIFY_OWNER'] = 'visitor:' + 'a' * 32
        try:
            def read(cookie):
                q = urllib.request.Request(root + '/api/settings', headers={'Cookie': 'cc_visitor=' + cookie})
                try:
                    with urllib.request.urlopen(q) as r:
                        return r.status, json.loads(r.read())
                except urllib.error.HTTPError as r:
                    return r.code, {}
            status, view = read('a' * 32)
            self.assertEqual(status, 200); self.assertTrue(view['can_edit'])
            self.assertEqual(read('b' * 32)[0], 403)
        finally:
            if old is None:
                os.environ.pop('CHATIFY_OWNER', None)
            else:
                os.environ['CHATIFY_OWNER'] = old
            srv.shutdown(); srv.server_close()


if __name__ == '__main__':
    unittest.main()
