import pathlib,unittest
class ProviderMotionStates(unittest.TestCase):
 def test_provider_identity_and_network_state_are_preserved(self):
  root=pathlib.Path(__file__).resolve().parents[1]/'chatify/web'
  js=(root/'settings.js').read_text();css=(root/'refinements.css').read_text()
  self.assertIn('existing=new Map([...seg.querySelectorAll("[data-p]")]',js)
  self.assertIn('seg.insertBefore(button,seg.children[i]||null)',js)
  self.assertIn('CCLoading.busy(button,"Testing...")',js)
  self.assertIn('restoreBusy();button.textContent="Test connection"',js)
  loading=(root/'loading.js').read_text()
  self.assertIn('btn.setAttribute("aria-busy", "true")',loading)
  self.assertIn('btn.removeAttribute("aria-busy")',loading)
  self.assertIn('connection-status-icon',js)
  self.assertIn('tc.dataset.running==="true"',js)
  self.assertIn('#seg .provider-selected',css)
