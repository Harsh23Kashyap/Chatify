import os, sys, unittest, json, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import chatify.server as server
from chatify import nerdload as nerdloadmod

class WorkspaceBase(unittest.TestCase):
    def setUp(self):
        self.saved = nerdloadmod.GALLERY_CHILDREN
    def tearDown(self):
        nerdloadmod.GALLERY_CHILDREN = self.saved
    def test_local_url_passthrough(self):
        nerdloadmod.GALLERY_CHILDREN = None
        self.assertEqual(server._workspace_base({'url': 'http://127.0.0.1:9001/'}), 'http://127.0.0.1:9001')
    def test_hosted_path_resolves_child_port(self):
        # Regression for 2026-10-24 live failure: hosted workspace url '/nerd-x/'
        # reached urllib as a relative path -> "unknown url type" on Check evidence.
        nerdloadmod.GALLERY_CHILDREN = {'nerd-x': {'port': 9123, 'owner': 'local'}}
        self.assertEqual(server._workspace_base({'url': '/nerd-x/'}), 'http://127.0.0.1:9123')
    def test_hosted_path_plain_port_entry(self):
        nerdloadmod.GALLERY_CHILDREN = {'nerd-x': 9124}
        self.assertEqual(server._workspace_base({'url': '/nerd-x/'}), 'http://127.0.0.1:9124')
    def test_missing_child_registration_is_honest(self):
        nerdloadmod.GALLERY_CHILDREN = {}
        with self.assertRaisesRegex(ValueError, 'not reachable yet'):
            server._workspace_base({'url': '/nerd-gone/'})
    def test_hosted_preflight_passes_only_the_callers_visitor_identity(self):
        observed=[]
        class Child(BaseHTTPRequestHandler):
            def log_message(self,*args):pass
            def reply(self,data):
                raw=json.dumps(data).encode();self.send_response(200);self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw)
            def do_GET(self):
                observed.append((self.path,self.headers.get('Cookie')))
                if self.path=='/api/workspace/sources':self.reply({'sources':[{'id':'fixture'}]})
                else:self.reply({'state':'done','results':[{'ok':True,'item':'fixture'}]})
            def do_POST(self):
                observed.append((self.path,self.headers.get('Cookie')))
                if self.path=='/api/workspace/preflight/review':self.reply({'ticket':'fixture'})
                else:self.reply({'id':'fixture-job'})
        child=ThreadingHTTPServer(('127.0.0.1',0),Child)
        thread=threading.Thread(target=child.serve_forever,daemon=True);thread.start()
        self.addCleanup(child.server_close);self.addCleanup(child.shutdown)
        nerdloadmod.GALLERY_CHILDREN={'nerd-owned':{'port':child.server_port,'owner':'visitor:'+'a'*32}}
        class Loader:
            def list(self,owner=None):
                return [{'id':'ws-owned','title':'Owned preview','url':'/nerd-owned/','running':True}]
        result=server.workspace_check(Loader(),'ws-owned',owner='visitor:'+'a'*32)
        self.assertTrue(result['ok'])
        self.assertEqual(len(observed),4)
        self.assertTrue(all(cookie=='cc_visitor='+'a'*32 for _,cookie in observed),observed)

if __name__ == '__main__':
    unittest.main()
