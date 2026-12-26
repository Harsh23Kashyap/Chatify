import pathlib,re,unittest
class AboutContinuity(unittest.TestCase):
 def test_catalog_keeps_existing_items(self):
  w=pathlib.Path(__file__).resolve().parents[1]/'chatify/web';js=(w/'about.js').read_text();css=(w/'about.css').read_text();catalog=(w/'featurecatalog.js').read_text()
  ids=re.findall(r"\['([a-z\-]+)',",catalog)
  self.assertEqual(len(ids),23,'the feature catalog is the source of truth for the About index')
  group_block=re.search(r"const GROUPS=(\[\[.*?\]\]);",js,re.S)
  self.assertIsNotNone(group_block,'the expanded index must declare its goal groups')
  grouped=re.findall(r"'([a-z\-]+)'",group_block.group(1))
  self.assertEqual(len(grouped),len(set(grouped)),'no feature may be listed under two goals')
  self.assertEqual(sorted(grouped),sorted(ids[6:]),'every catalog entry past the first six tabs must appear in a goal group, so grouping can never drop a feature')
  self.assertIn('if(!panel.children.length||(!expanded&&active>5)',js)
  self.assertIn('@keyframes feature-reveal',css)
