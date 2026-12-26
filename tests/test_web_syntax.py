import subprocess,shutil,unittest
from pathlib import Path
class WebSyntax(unittest.TestCase):
 @unittest.skipUnless(shutil.which('node'),'Node optional syntax check')
 def test_all_javascript_parses(self):
  for path in (Path(__file__).resolve().parents[1]/'chatify/web').glob('*.js'):
   with self.subTest(file=path.name):
    p=subprocess.run(['node','--check',str(path)],capture_output=True,text=True);self.assertEqual(p.returncode,0,p.stderr)
 def test_background_marker_updates_on_input_and_upload(self):
  s=(Path(__file__).resolve().parents[1]/'chatify/web/settings.js').read_text();self.assertIn('marker.hidden=!!get(f)',s);self.assertIn('setv(f,data);syncMarker()',s);self.assertIn('if(!value){link.setAttribute("aria-invalid","false");file.value="";setv(f,"");syncMarker()',s);self.assertIn('candidate.onload=',s);self.assertIn('Previous background kept.',s)

 def test_optional_workspace_marker_tracks_input(self):
  s=(Path(__file__).resolve().parents[1]/'chatify/web/configstate.js').read_text();self.assertIn("if(typeof value==='string'||value===null)",s);self.assertIn('marker.hidden=!!input.value.trim()',s);self.assertIn("input.addEventListener('input',sync)",s)

 def test_fallback_is_typed_not_null_text(self):
  s=(Path(__file__).resolve().parents[1]/'chatify/web/configstate.js').read_text();self.assertIn("path.join('.')==='provider.fallback'",s);self.assertIn('read?read():',s);self.assertIn('if(!enabled.checked)return null',s);self.assertNotIn("input.placeholder='(not filled)'",s)

 def test_extension_text_preserves_multiline_and_numbers_are_not_empty_zero(self):
  s=(Path(__file__).resolve().parents[1]/'chatify/web/configstate.js').read_text();self.assertIn("value.includes('\\n')||path[0]==='prompt'",s);self.assertIn("multiline?'textarea':'input'",s);self.assertIn("number(input,path.join('.'))",s);self.assertIn("if(!input.value.trim()||!input.checkValidity()||!Number.isFinite(Number(input.value)))",s)

class QaDisplayFixes(unittest.TestCase):
 def test_temp_export_explains_and_facts_json_stripped(self):
  s=(Path(__file__).resolve().parents[1]/'chatify/web/app.js').read_text()
  self.assertIn('Temporary chats are not saved, so there is no export. Copy the answer instead.',s)
  self.assertIn('_FACTS_JSON:',s.split('function plainText')[1].split('function ')[0])
class ScopeLabelCopy(unittest.TestCase):
 def test_scope_shows_label_not_raw_source_id(self):
  s=(Path(__file__).resolve().parents[1]/'chatify/web/app.js').read_text()
  self.assertIn('function scopeLabel(scope)',s)
  self.assertIn('"My uploads"',s.split('function scopeLabel')[1].split('function ')[0])
  self.assertNotIn('S.scope.document || S.scope.source',s)
  self.assertNotIn('t.scope.document || t.scope.source',s)
