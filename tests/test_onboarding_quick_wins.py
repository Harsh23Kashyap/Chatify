"""Demo-review 2026-12-19 onboarding/gallery quick wins (lane A2).

Static checks in the style of test_guided_tours: each assertion pins a
user-visible behaviour that the review found broken.
"""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
W = ROOT / "chatify/web"


def read(p):
    return (ROOT / p).read_text()


class SplashAndGalleryLoading(unittest.TestCase):
    def test_veil_label_uses_spaced_text_not_raw_textcontent(self):
        s = read("chatify/web/loading.js")
        # Card links concatenate title/description/tags in textContent; the
        # veil must build a spaced label (aria-label first) instead.
        self.assertIn("aria-label", s)
        self.assertIn("labelFor", s)
        self.assertNotIn('leave((a.textContent || "").trim())', s)
        nav = read("chatify/web/navflow.js")
        self.assertNotIn('CCLoading.leave((a.textContent || "").trim())', nav)

    def test_veil_shows_before_navigation_not_after_a_delay(self):
        # navflow navigates ~150ms after the click; a 160ms veil delay meant
        # slow navigations showed the faded-out page (blank) for 19-56s.
        s = read("chatify/web/loading.js")
        self.assertNotIn("}, 160);", s)
        self.assertIn("Still loading", s)  # long-wait recovery copy

    def test_gallery_cards_name_their_action(self):
        s = read("chatify/server.py")
        self.assertIn('aria-label="Open %s"', s)
        self.assertIn('class="g-open">Open %s', s)

    def test_gallery_badges_wrap_instead_of_clipping(self):
        s = read("chatify/web/gallery.html")
        self.assertNotIn("mask-image:linear-gradient(to right,#000 78%", s)
        self.assertIn("Free demos; daily limits apply", s)


class RunLocally(unittest.TestCase):
    def test_every_command_snippet_has_copy(self):
        s = read("chatify/web/run-locally.html")
        for snippet in ("uvInstallUnix", "uvInstallWindows", "uvVersion", "mainCmd"):
            self.assertIn('data-copy="%s"' % snippet, s)
            self.assertIn('id="%s"' % snippet, s)

    def test_long_commands_wrap_on_narrow_screens(self):
        s = read("chatify/web/run-locally.html")
        self.assertIn("white-space:pre-wrap", s)
        self.assertNotIn("scroll sideways to read a long line", s)

    def test_command_not_found_is_a_troubleshooting_step_not_a_diagnosis(self):
        s = read("chatify/web/run-locally.html")
        self.assertNotIn('the window was not reopened yet', s)
        self.assertIn("PATH", s)


class ReplayGuide(unittest.TestCase):
    def test_hidden_custom_select_resolves_to_visible_button(self):
        # #style is display:none once customselect enhances it, so the depth
        # step had no visible target/highlight.
        s = read("chatify/web/tour.js")
        self.assertIn("cs-native", s)
        self.assertIn(".cs-btn", s)

    def test_citation_step_does_not_assume_an_answer_exists(self):
        s = read("chatify/web/tour.js")
        self.assertIn("When an answer arrives", s)

    def test_new_chat_step_targets_the_new_chat_button(self):
        s = read("chatify/web/tour.js")
        self.assertIn('"target": "#newChat"', s)


class About(unittest.TestCase):
    def test_import_feature_uses_plain_label(self):
        s = read("chatify/web/featurecatalog.js")
        self.assertNotIn("Drop in a Nerd", s)
        self.assertIn("Import an app (ZIP/YAML)", s)

    def test_readonly_configuration_features_are_labelled_before_click(self):
        s = read("chatify/web/about.js")
        self.assertIn("configuration_readonly", s)
        self.assertIn("Owner/local only", s)

    def test_temporary_cta_actually_opens_temporary_chat(self):
        self.assertIn("temporary=1", read("chatify/web/about.js"))
        self.assertIn("temporary", read("chatify/web/app.js").split("URLSearchParams")[1][:200])


class LatencyAndHumanCopy(unittest.TestCase):
    def test_answer_wait_sets_a_time_expectation(self):
        s = read("chatify/web/app.js")
        self.assertIn("can take", s)
        self.assertIn("Stop", s)

    def test_disclaimer_is_not_a_medical_template(self):
        for p in ("chatify/web/app.js", "chatify/answer_status.py"):
            self.assertNotIn("outcome actually studied", read(p), p)


if __name__ == "__main__":
    unittest.main()
