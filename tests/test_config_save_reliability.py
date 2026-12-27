import pathlib, unittest
ROOT = pathlib.Path(__file__).resolve().parents[1]
def read(p): return (ROOT/p).read_text()
class ConfigSaveReliability(unittest.TestCase):
    def test_no_duplicate_output_limit(self):
        s=read('chatify/web/configstate.js')
        self.assertIn("provider:['type','model','base_url','temperature','max_output_tokens']",s)
    def test_additional_fields_dirty_and_inline_save(self):
        s=read('chatify/web/configstate.js')
        for needle in ['Unsaved additional-field changes','workspace-fields-inline-save','beforeunload','These fields save only with Save source and additional fields']:
            self.assertIn(needle,s)
    def test_apply_one_click_and_dirty_guard(self):
        s=read('chatify/web/settingssimple.js')
        for needle in ['beforeunload','Unsaved answer changes']:
            self.assertIn(needle,s)
        # The dirty line holds its own height and is toggled with visibility, so the Apply
        # button no longer moves under the pointer. The pointerdown suppression that used to
        # keep the click on the moving button broke the focus ring, so it is gone on purpose
        # and must not come back as a fix for the same problem.
        self.assertNotIn("addEventListener('pointerdown'",s,
            'the focus-ring-breaking pointerdown workaround was replaced by a reserved line')
        # Typing also writes "Model settings changed..." into #testres above Apply.
        # That status keeps a fixed slot too, and simple mode must not collapse the
        # empty slot, or Apply moves down as soon as the field is edited.
        css=read('chatify/web/settings.css')
        self.assertIn('#testres{min-height:18px}',css,
            'the test-connection status reserves its line so Apply does not move')
        self.assertNotIn('#testres:empty{display:none}',read('chatify/web/settingstabs.css'),
            'simple mode keeps the empty test-status slot instead of collapsing it')
    def test_output_limit_help_and_step(self):
        s=read('chatify/web/settings.html')
        self.assertNotIn('Higher limits may cost more. Deep searches',s)
        self.assertIn('step="1" value="4096"',s)
    def test_timeout_apply_exception_and_dirty_clear(self):
        # Main's Apply saves provider.timeout; scope copy must say so and the
        # additional-field dirty state must clear (with a fresh revision) when it does.
        s=read('chatify/web/configstate.js')
        for needle in ['These fields save only with Save source and additional fields. The answer settings do not write them.',
                       'Apply saves only the provider timeout among these fields',
                       'Provider timeout saved','d.revision=latest.revision']:
            self.assertIn(needle,s)
        self.assertIn('Apply saves answer settings and the provider timeout',
                      read('chatify/web/settingssimple.js'))
    def test_toggle_label_syncs(self):
        s=read('chatify/web/settings.js')
        self.assertIn("state.textContent=e.target.checked?'On':'Off'",s)
    def test_compact_step_badge_follows_step(self):
        # The compact bar's number badge sits outside .build-step, so goStep's
        # per-step loop never reached it and it stayed "1" beside "Step 5 of 6".
        s=read('chatify/web/build.js')
        self.assertIn('.build-steps-mobile .build-step-num',s)
    def test_stepper_labels_not_ellipsized(self):
        s=read('chatify/web/build.css')
        self.assertIn('.build-step-label{flex:0 0 auto',s)
class NoDuplicateEditors(unittest.TestCase):
    def test_dedicated_sections_not_repeated_as_more_settings(self):
        s=read('chatify/web/configstate.js')
        self.assertIn("const dedicated=new Set(['sources','pipeline_prompts','helper_drafts','appearance','api_suggestions'])",s)
if __name__=='__main__': unittest.main()
