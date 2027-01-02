import json, tempfile, threading, unittest, urllib.request, urllib.error, time, os
from http.server import ThreadingHTTPServer
from unittest.mock import patch
from chatify import schema, shared_access
from chatify.store import Store
from chatify.pipeline import Engine
from chatify.server import make_handler

class SharedBoundary(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.cfg=schema.validate({'sources':[],'server':{'public':True},'storage':{'path':self.tmp.name+'/store.db'}});self.cfg['_dir']=self.tmp.name;self.cfg['_shared_gallery_builtin']=True
  self.store=Store(self.cfg['storage']['path']);self.engine=Engine(self.cfg,self.store);self.server=ThreadingHTTPServer(('127.0.0.1',0),make_handler(self.cfg,self.engine));threading.Thread(target=self.server.serve_forever,daemon=True).start();self.root='http://127.0.0.1:'+str(self.server.server_port)
 def tearDown(self):self.server.shutdown();self.server.server_close();self.tmp.cleanup()
 def call(self,path,body=None,cookie='a'*32,method=None):
  h={'Content-Type':'application/json','X-Forwarded-For':'127.0.0.1'}
  if cookie:h['Cookie']='cc_visitor='+cookie
  q=urllib.request.Request(self.root+path,data=None if body is None else json.dumps(body).encode(),headers=h,method=method)
  try:
   with urllib.request.urlopen(q) as r:return r.status,r.read(),r.headers
  except urllib.error.HTTPError as r:return r.code,r.read(),r.headers
 def test_shared_config_and_key_families_denied_reads_and_writes(self):
  # Building a visitor's own app is allowed (see test_visitor_build_boundary).
  # Everything that writes or reveals the shared app's own configuration, keys,
  # prompts, theme, versions or exports stays denied.
  families=['configuration-state','settings/versions','settings/publish/package','settings/guide','prompts','prompts/save','prompts/reset','prompts/test','prompts/generate','websearch/status','websearch/key','websearch/source','catalog','catalog/key','source-credentials','provider/key','budget','docs-freshness','app-export','app-export-check','hardware','states','states/save','states/load','states/delete','ollama/setup','ollama/pull','nerds/review','nerds/load','nerds/recover','workspace/status','workspace/preflight/run','codegen/infer','future-admin-route']
  before=self.engine.prompts._load().copy()
  with patch.object(self.engine.provider,'complete',side_effect=AssertionError('no provider invocation')):
   for family in families:
    for method in ['GET','POST','PUT','PATCH','DELETE','HEAD']:
     # HEAD is routed like GET (page headers without a body), so management
     # families now deny it with the same 403 as GET; PUT/PATCH/DELETE stay 501.
     with self.subTest(family=family,method=method):self.assertEqual(self.call('/api/'+family,{} if method!='GET' else None,method=method)[0],403 if method in ('GET','POST','HEAD') else 501)
  self.assertEqual(self.engine.prompts._load(),before)
 def test_shared_theme_and_guide_writes_blocked(self):
  for path in ['/api/theme','/api/guide-seen']:
   self.assertEqual(self.call(path,{'theme':{'mode':'dark'},'key':'cc_tour'})[0],403)
  status,body,_=self.call('/api/theme');self.assertEqual(status,200);self.assertFalse(json.loads(body)['can_edit'])
  self.assertEqual(json.loads(self.call('/api/guide-seen')[1]),{})
 def test_missing_and_bad_cookie_fail_before_shared_local_state(self):
  for cookie in [None,'invalid','../escape']:
   for path in ['/api/chats','/api/profile','/api/export-all']:
    self.assertEqual(self.call(path,cookie=cookie)[0],403)
  self.assertEqual(self.call('/api/health',cookie=None)[0],200)
 def test_public_chat_profile_history_remain_owner_scoped(self):
  chat=json.loads(self.call('/api/chats',{'title':'Visitor A privatechat'})[1])['id']
  self.call('/api/profile',{'text':'A profile'})
  a=json.loads(self.call('/api/chats')[1]);b=json.loads(self.call('/api/chats',cookie='b'*32)[1]);self.assertEqual(a[0]['id'],chat);self.assertEqual(b,[])
  self.assertEqual(json.loads(self.call('/api/profile',cookie='b'*32)[1])['text'],'')
  with patch.object(self.engine,'ask',return_value={'answer':'Fixture answer','evidence':[]}) as ask:
   self.assertEqual(self.call('/api/ask',{'chat':chat,'question':'Fixture question'})[0],200);self.assertEqual(ask.call_args.args[0],'visitor:'+'a'*32)
 def test_settings_notice_has_no_editor_or_model_requests(self):
  status,body,headers=self.call('/settings.html',cookie=None);self.assertEqual(status,200);text=body.decode();self.assertIn('This shared app is read-only',text);self.assertNotIn('<script',text);self.assertNotIn('<input',text);self.assertIn('cc_visitor=',headers['Set-Cookie'])
  # The read-only notice is never served as a file. Builder assets are static
  # files and are served; the shared configuration they would edit is denied at
  # the API boundary instead.
  self.assertEqual(self.call('/shared-settings.html')[0],403)
  self.assertEqual(self.call('/foo/../shared-settings.html')[0],403)
 def test_guided_draft_uses_editor_shell_without_shared_settings(self):
  status,body,_=self.call('/settings.html?from=guided&parent=1&draft='+'a'*32)
  self.assertEqual(status,200)
  self.assertIn(b'guided-draft-only',body)
  self.assertIn(b'/appbuilder.js',body)
  self.assertNotIn(b'/settings.js',body)
  self.assertIn(b'This shared app is read-only',self.call('/settings.html?from=guided&draft=invalid')[1])

 def test_build_page_is_the_real_builder_and_settings_alias_stays_readonly(self):
  status,body,_=self.call('/build.html');self.assertEqual(status,200)
  self.assertIn(b'Build with AI',body);self.assertIn(b'id="buildBrief"',body);self.assertNotIn(b'This shared app is read-only',body)
  self.assertIn(b'This shared app is read-only',self.call('/foo/../settings.html')[1])
 def test_config_and_deephealth_do_not_resolve_or_expose_key_details(self):
  with patch('chatify.providers._key',side_effect=AssertionError('shared config must not inspect keys')):
   status,body,_=self.call('/api/config');self.assertEqual(status,200)
  view=json.loads(body);self.assertEqual(set(view['provider']),{'type','model'})
  health=json.loads(self.call('/api/health?deep=1')[1]);self.assertEqual(health,{'ok':True})
 def test_visitor_uploads_and_foreign_chat_operations_remain_isolated(self):
  chat=json.loads(self.call('/api/chats',{'title':'A'})[1])['id']
  self.call('/api/uploads',{'name':'A.txt','text':'Only A'})
  self.assertEqual(json.loads(self.call('/api/uploads',cookie='b'*32)[1]),[])
  self.assertEqual(len(json.loads(self.call('/api/uploads')[1])),1)
  self.assertNotEqual(self.call('/api/delete',{'chat':chat},cookie='b'*32)[0],200)
  self.assertEqual(len(json.loads(self.call('/api/chats')[1])),1)
 def test_visitor_can_remove_their_own_upload_on_a_shared_app(self):
  # The Add sources dialog's Remove control posts to /api/remove-upload. It used
  # to be denied here while /api/delete-upload was allowed, so a visitor on a
  # gallery app could add a file and never take it out (403 read-only). Both
  # handlers delete only from the caller's own store.
  added=json.loads(self.call('/api/uploads',{'name':'A.txt','text':'Only A'})[1])
  mine=json.loads(self.call('/api/uploads')[1])[0]['id']
  self.assertEqual(self.call('/api/remove-upload',{'id':mine},cookie='b'*32)[0],200)
  self.assertEqual([u['name'] for u in json.loads(self.call('/api/uploads')[1])],['A.txt'],'another visitor must not be able to remove A\'s upload')
  status,body,_=self.call('/api/remove-upload',{'id':mine})
  self.assertEqual(status,200)
  self.assertEqual(json.loads(body)['uploads'],[])
  self.assertEqual(json.loads(self.call('/api/uploads')[1]),[])
  self.assertEqual(self.call('/api/remove-upload',{})[0],400)
 def test_visitor_note_action_stays_private(self):
  ticket=json.loads(self.call('/api/actions/prepare',{'tool':'save_note','args':{'title':'A note','text':'private A'}})[1])['ticket']
  self.assertNotEqual(self.call('/api/actions/execute',{'ticket':ticket},cookie='b'*32)[0],200)
  self.assertTrue(json.loads(self.call('/api/actions/execute',{'ticket':ticket})[1])['saved'])
 def test_shared_flag_not_public_or_portable_user_setting(self):
  view=json.loads(self.call('/api/config')[1]);self.assertTrue(view['configuration_readonly']);self.assertIn('app building are read-only',view['app']['footer']);self.assertNotIn('_shared_gallery_builtin',view);self.assertEqual(view['auth'],'none');self.assertNotIn('key_present',view['provider'])
 def test_paid_preview_blocks_generation_before_engine_and_quota(self):
  # A configured dollar guard already fails closed in Budget. Surface that
  # honestly before the pipeline can mask it as a question-check refusal.
  self.cfg['provider']['type']='openai'
  self.cfg['budget']['spend_cap_usd']=0
  # make_handler owns the budget instance; make a handler with this config.
  server=ThreadingHTTPServer(('127.0.0.1',0),make_handler(self.cfg,self.engine))
  threading.Thread(target=server.serve_forever,daemon=True).start()
  old=self.root;self.root='http://127.0.0.1:'+str(server.server_port)
  try:
   before=self.store.export_all('visitor:'+'a'*32)
   with patch.object(self.engine,'ask',side_effect=AssertionError('no generation')),patch.object(self.engine,'ask_stream',side_effect=AssertionError('no generation')):
    for path in ['/api/ask','/api/ask-stream','/api/regenerate']:
     status,body,_=self.call(path,{'question':'Find RAG papers'})
     self.assertEqual(status,429);self.assertIn('Paid answers are disabled',json.loads(body)['error'])
   self.assertEqual(self.store.export_all('visitor:'+'a'*32),before)
  finally:
   self.root=old;server.shutdown();server.server_close()
 def test_preview_only_app_is_not_blocked_by_the_spend_cap(self):
  # A passages-only app answers from records and never calls a model, so a zero dollar
  # cap must not gate it: the gate used to fire before the free preview code could run.
  self.cfg['provider']['type']='openai'
  self.cfg['budget']['spend_cap_usd']=0
  self.cfg['prompt']['source_preview_only']=True
  server=ThreadingHTTPServer(('127.0.0.1',0),make_handler(self.cfg,self.engine))
  threading.Thread(target=server.serve_forever,daemon=True).start()
  old=self.root;self.root='http://127.0.0.1:'+str(server.server_port)
  try:
   self.assertTrue(json.loads(self.call('/api/config')[1])['preview_only'],'the composer needs to know this app answers with records')
   with patch.object(self.engine.provider,'complete',side_effect=AssertionError('no model call in a records-only app')),patch.object(self.engine.provider,'stream',side_effect=AssertionError('no model call in a records-only app')):
    status,body,_=self.call('/api/ask',{'question':'Find RAG papers'})
   self.assertEqual(status,200,body)
   answer=json.loads(body)
   self.assertNotEqual(answer['model_status'],'no_key')
   self.assertFalse(answer['answer_verified'])
  finally:
   self.root=old;server.shutdown();server.server_close()
 def test_nonshared_standalone_keeps_local_edit_permission(self):
  self.cfg.pop('_shared_gallery_builtin');self.assertEqual(self.call('/api/settings')[0],200);self.assertTrue(json.loads(self.call('/api/settings')[1])['can_edit'])
 def test_default_deny_method_matrix(self):
  for method in ['GET','POST','PUT','PATCH','DELETE','HEAD','OPTIONS']:
   self.assertFalse(shared_access.allowed('/api/new-admin-method',method))
  for p in shared_access.VISITOR_POSTS:self.assertTrue(shared_access.allowed(p,'POST'));self.assertFalse(shared_access.allowed(p,'DELETE'))
 def test_workspace_check_runs_only_for_the_callers_own_workspace(self):
  class Alive:
   def poll(self): return None
  loader=self.engine.nerd_loader
  loader.workspaces['ws-a']={'title':'Visitor A app','url':'http://127.0.0.1:9','owner':'visitor:'+'a'*32,'process':Alive()}
  # The visitor who launched it gets past the shared gate and reaches the check;
  # the closed loopback port is what stops it, not the read-only boundary.
  status,body,_=self.call('/api/settings/build/workspace-check',{'workspace':'ws-a'},cookie='a'*32)
  message=json.loads(body).get('error','')
  self.assertNotEqual(status,403)
  self.assertNotIn('read-only',message)
  self.assertIn('not answering',message)
  # Another visitor naming the same workspace is refused as unknown, and the
  # reply does not confirm that the workspace exists.
  status,body,_=self.call('/api/settings/build/workspace-check',{'workspace':'ws-a'},cookie='b'*32)
  message=json.loads(body).get('error','')
  self.assertIn(status,(400,403))
  self.assertIn('Unknown workspace',message)
  self.assertNotIn('Visitor A app',body.decode())

class ImportedProxyPreserved(unittest.TestCase):
 def test_preexisting_owner_bound_child_not_marked_shared(self):
  from chatify import server, nerdload
  from tests.test_gallery import _write_gallery
  old_children,old_register=nerdload.GALLERY_CHILDREN,nerdload.GALLERY_REGISTER
  self.addCleanup(setattr,nerdload,"GALLERY_CHILDREN",old_children);self.addCleanup(setattr,nerdload,"GALLERY_REGISTER",old_register)
  servers=[];real=server.LocalHTTPServer
  def factory(*args,**kwargs):
   address,handler=args
   if address[1]==8080:address=(address[0],0)
   srv=real(address,handler,**kwargs);servers.append(srv);return srv
  with tempfile.TemporaryDirectory() as d:
   _write_gallery(d)
   p=d+'/gallery.yaml';text=open(p).read().replace('type: openai, model: gpt-4o-mini, api_key_env: OPENAI_API_KEY','type: mock');open(p,'w').write(text)
   with patch.object(server,'LocalHTTPServer',side_effect=factory):
    t=threading.Thread(target=server.serve_gallery,args=(p,),kwargs={'host':'127.0.0.1','port':0},daemon=True);t.start()
    for _ in range(100):
     if len(servers)>=3:break
     time.sleep(.01)
   try:
    cfg=schema.validate({'server':{'public':True},'storage':{'path':d+'/imported.db'}});cfg['_dir']=d
    imported=ThreadingHTTPServer(('127.0.0.1',0),make_handler(cfg,Engine(cfg,Store(cfg['storage']['path']))));threading.Thread(target=imported.serve_forever,daemon=True).start()
    nerdload.GALLERY_CHILDREN['nerd-existing']={'port':imported.server_port,'owner':'visitor:'+'a'*32}
    root='http://127.0.0.1:'+str(servers[-1].server_port)
    def read(cookie,path):
     req=urllib.request.Request(root+path,headers={'Cookie':'cc_visitor='+cookie})
     try:
      with urllib.request.urlopen(req) as r:return r.status,r.read()
     except urllib.error.HTTPError as e:return e.code,e.read()
    # Authenticated loopback registration cannot overwrite either built-in
    # or previously registered child entries, even with a valid parent HMAC.
    before=dict(nerdload.GALLERY_CHILDREN)
    nerdload.GALLERY_CHILDREN['nerd-built'] = before['alpha']
    for slug in ['nerd-existing','nerd-built']:
     request=urllib.request.Request(root+'/__cc_nerds',data=json.dumps({'parent':'nerd-existing','slug':slug,'port':imported.server_port}).encode(),headers={'Content-Type':'application/json','X-CC-Token':nerdload._reg_token('nerd-existing')},method='POST')
     with self.assertRaises(urllib.error.HTTPError) as denied:urllib.request.urlopen(request)
     self.assertEqual(denied.exception.code,409)
     self.assertEqual(nerdload.GALLERY_CHILDREN[slug], before.get(slug,before['alpha']))
    status,body=read('a'*32,'/nerd-existing/api/settings');self.assertEqual(status,200);self.assertTrue(json.loads(body)['can_edit'])
    self.assertEqual(read('b'*32,'/nerd-existing/api/settings')[0],403)
    status,body=read('a'*32,'/alpha/api/settings');self.assertEqual(status,200);view=json.loads(body)
    self.assertFalse(view['can_edit']);self.assertTrue(view['can_build']);self.assertNotIn('api_key',json.dumps(view))
   finally:
    imported.shutdown();imported.server_close()
    for srv in reversed(servers):srv.shutdown();srv.server_close()
if __name__=='__main__':unittest.main()
