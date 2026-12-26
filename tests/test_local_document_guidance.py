import pathlib, unittest
ROOT = pathlib.Path(__file__).resolve().parents[1]
def read(p): return (ROOT/p).read_text()

class LocalDocumentGuidance(unittest.TestCase):
    # 19 Dec review, document setup: Document freshness points at a local_files source, but
    # the only add action in Sources and APIs was "Add Custom API source", which builds an
    # HTTP/JSON draft. The panel has to say where a local folder actually goes.
    def test_sources_panel_says_where_local_documents_go(self):
        s = read('chatify/web/configstate.js')
        self.assertIn('Your own documents are not added here.', s)
        self.assertIn('local_files source in the app file', s)
        self.assertIn('folder such as docs/', s)
        # The guidance must stay next to the custom-API action, not drift into another panel.
        i = s.index('sourceBox.append(addSource);')
        j = s.index('Your own documents are not added here.')
        self.assertLess(j - i, 600, 'the guidance sits with the add-source action')
    def test_document_freshness_still_points_at_sources_and_apis(self):
        s = read('chatify/web/settings.js')
        self.assertIn('No local document folders configured', s)
        self.assertIn('Sources and APIs', s)

if __name__ == '__main__': unittest.main()
