import importlib.util, pathlib, unittest
spec=importlib.util.spec_from_file_location('ci_browser_suite',pathlib.Path(__file__).parent/'ci/browser_suite.py')
suite=importlib.util.module_from_spec(spec);spec.loader.exec_module(suite)
class BrowserOrchestrationTests(unittest.TestCase):
 def test_every_script_classified(self):
  # Assert the property, not a count: every script on disk is classified and the
  # manifest invents nothing. A fixed number turns every new contract into a red job.
  m=suite.load_manifest()
  on_disk={p.name for p in (suite.ROOT/'tests').glob('*.cjs')}|{'tour_browser.py','workspace_drop_browser.py'}
  self.assertEqual(set(m['cases'])|set(m['excluded']),on_disk)
  self.assertTrue(m['cases']);self.assertTrue(m['excluded'])
 def test_known_fixture_routes(self):
  m=suite.load_manifest()['cases']
  for name,kind in [('question-nav.cjs','strict'),('pickers_browser.cjs','strict'),('builder_apply_saved_e2e_browser.cjs','trip'),('builder_confirmed_split_video_browser.cjs','generic'),('builder_mounted_preview_browser.cjs','mounted'),('builder_brand_retry_e2e_browser.cjs','brand'),('ten_actual_palettes_browser.cjs','self'),('shared_gallery_boundary_browser.cjs','gallery'),('uncited_browser.cjs','self'),('builder_hosted_save_scope_browser.cjs','parent')]:self.assertEqual(m[name],kind)
 def test_expanded_contracts(self):
  self.assertEqual(len(suite.variants('button_press_feedback_inventory_browser.cjs')),4)
  self.assertTrue(all(v[2]['RELEASE_LEVEL']=='full' for v in suite.variants('button_press_feedback_inventory_browser.cjs')))
  wizard=suite.variants('wizard_launch_retry_harness.cjs')
  self.assertEqual(len(wizard),8)
  self.assertEqual({v[0] for v in wizard},{'retry-ticket','expired-review','start-wires-url','back-and-return','base-prefixed-live','base-prefixed-dead','versions-readonly-workspace','versions-readonly-noworkspace'})
  self.assertEqual(len(suite.variants('advanced_all_sections_group_motion_browser.cjs')),4)
 def test_no_credential_forwarding(self):
  import os
  from unittest.mock import patch
  with patch.dict(os.environ,{'OPENAI_API_KEY':'not-real','GITHUB_TOKEN':'not-real'}):
   self.assertNotIn('OPENAI_API_KEY',suite.base_env());self.assertNotIn('GITHUB_TOKEN',suite.base_env())
 def test_download_directory_can_be_overridden_without_forwarding_credentials(self):
  import os
  from unittest.mock import patch
  with patch.dict(os.environ,{'CHATIFY_DOWNLOADS_DIR':'/tmp/chatify-test-downloads','CHROME_EXECUTABLE':'/opt/test/chrome','PYTHON_EXECUTABLE':'/opt/test/python','OPENAI_API_KEY':'not-real'}):
   self.assertEqual(suite.base_env()['CHATIFY_DOWNLOADS_DIR'],'/tmp/chatify-test-downloads')
   self.assertEqual(suite.base_env()['CHROME_EXECUTABLE'],'/opt/test/chrome')
   self.assertEqual(suite.base_env()['PYTHON_EXECUTABLE'],'/opt/test/python')
   self.assertNotIn('OPENAI_API_KEY',suite.base_env())
 def test_native_zoom_uses_host_driver_on_macos_and_xvfb_on_linux(self):
  from unittest.mock import patch
  with patch.object(suite.sys,'platform','darwin'):
   mac=suite.case_command('settings_native_browser_zoom_browser.cjs',[])
   self.assertEqual(mac[0],'node')
  with patch.object(suite.sys,'platform','linux'):
   linux=suite.case_command('settings_native_browser_zoom_browser.cjs',[])
   self.assertEqual(linux[:2],['xvfb-run','-a'])
   self.assertEqual(linux[2],'node')
 def test_shards_cover_once(self):
  cases=sorted(suite.load_manifest()['cases']);seen=[]
  for shard in range(12):seen.extend(n for n in cases if suite.shard_of(n,12)==shard)
  self.assertEqual(sorted(seen),cases)
 def test_shard_membership_does_not_move_when_a_case_is_added(self):
  # A new contract used to shift every later case one shard along, so an unrelated
  # green contract could go red just by gaining an alphabetical neighbour.
  cases=sorted(suite.load_manifest()['cases'])
  before={n:suite.shard_of(n,12) for n in cases}
  after={n:suite.shard_of(n,12) for n in cases+['a_case_that_does_not_exist_yet_browser.cjs']}
  self.assertEqual(before,{n:after[n] for n in cases})
  sizes={s:sum(1 for n in cases if suite.shard_of(n,12)==s) for s in range(12)}
  self.assertEqual(set(sizes),set(range(12)),sizes)
  self.assertLessEqual(max(sizes.values())-min(sizes.values()),12,sizes)
