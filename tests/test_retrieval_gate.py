import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from chatify.pipeline import relevance_gate, _gate_stems, _NO_KEY_WHY, Engine
from chatify import providers


def ev(n, title, text):
    return {"n": n, "title": title, "text": text, "score": 1.0 / n, "id": str(n), "source": "wikipedia"}


class Gate(unittest.TestCase):
    Q = "How often should I water tomatoes on a balcony - and what do deep watering and drainage really mean?"
    # The exact irrelevant citation set the live demo returned for Q before this fix.
    JUNK = [ev(1, "Halloween (franchise)", "Halloween is an American slasher media franchise that consists of thirteen films."),
            ev(2, "Vanilla Ice", "Robert Matthew Van Winkle, known professionally as Vanilla Ice, is a rapper."),
            ev(3, "Elite (TV series)", "Elite is a Spanish teen drama series created for Netflix."),
            ev(4, "West Side Story (2021 film)", "West Side Story is a 2021 American musical romantic drama film.")]
    GOOD = ev(5, "Gardening in restricted spaces",
              "Restricted space gardens can be located on small lawns, balconies, patios, porches, rooftops, inside the home, and watering and drainage need attention in containers.")

    def test_irrelevant_popular_pages_dropped(self):
        out = relevance_gate(self.Q, self.JUNK + [self.GOOD])
        self.assertEqual([e["title"] for e in out], ["Gardening in restricted spaces"])

    def test_all_irrelevant_returns_empty_for_clarify(self):
        self.assertEqual(relevance_gate(self.Q, self.JUNK), [])

    def test_single_shared_word_is_a_mention_not_a_match(self):
        weak_only = ev(6, "Permanente Quarry", "The Permanente Quarry is a limestone quarry and cement plant in California.")
        self.assertEqual(relevance_gate("How do I prune a money plant and when is the best season?", [weak_only]), [])

    def test_no_question_words_passes_through(self):
        self.assertEqual(relevance_gate("???", self.JUNK), self.JUNK)
        self.assertEqual(relevance_gate(self.Q, []), [])

    def test_relative_floor_keeps_strong_drops_weak(self):
        q = "What is a good weekly strength training routine for beginners?"
        strong = ev(1, "Strength training", "Strength training or resistance training is the performance of physical exercises designed to improve strength; beginners often follow a weekly routine.")
        weak = ev(2, "Shinmai Fukei Kiruko-san", "A weekly manga series about a former soldier.")
        titles = [e["title"] for e in relevance_gate(q, [strong, weak])]
        self.assertIn("Strength training", titles)
        self.assertNotIn("Shinmai Fukei Kiruko-san", titles)

    def test_variant_stemming_matches_inflections(self):
        s = _gate_stems("watering the tomatoes on balconies")
        self.assertIn("water", s)
        self.assertIn("tomato", s)
        self.assertIn("balcony", s)

    def test_capitalized_entity_anchors_retrieval(self):
        # R4 review 2026-10-25: "Cloud Formation and Dynamics in Cool Dwarf and
        # Hot Exoplanetary Atmospheres" (no Jupiter anywhere) displayed for
        # "What are recent findings about atmospheres of hot Jupiter exoplanets?"
        # A capitalized mid-question word is a named entity and anchors like an
        # all-caps acronym.
        q = "What are recent findings about atmospheres of hot Jupiter exoplanets?"
        overcast = ev(1, "Overcast mornings and clear evenings in hot Jupiter exoplanet atmospheres",
                      "Hot Jupiter exoplanet atmospheres show morning cloud coverage and clear evenings.")
        cooldwarf = ev(2, "Cloud Formation and Dynamics in Cool Dwarf and Hot Exoplanetary Atmospheres",
                       "Brown dwarfs, L and T dwarfs and exoplanets: thermal energy balance, cloud formation, and dynamics of cool dwarf and hot exoplanetary atmospheres.")
        ultrahot = ev(3, "The Atmospheric Circulation of Ultra-hot Jupiters",
                      "Ultra-hot Jupiter atmospheres: hydrodynamical simulations of hot Jupiter circulation.")
        titles = [e["title"] for e in relevance_gate(q, [overcast, cooldwarf, ultrahot])]
        self.assertNotIn("Cloud Formation and Dynamics in Cool Dwarf and Hot Exoplanetary Atmospheres", titles)
        self.assertIn("Overcast mornings and clear evenings in hot Jupiter exoplanet atmospheres", titles)


class QueryWords(unittest.TestCase):
    def test_short_query_drops_question_words(self):
        eng = Engine.__new__(Engine)
        eng.cfg = {"retrieval": {}, "provider": {"type": "mock"}, "sources": [{"type": "wikipedia"}]}
        qs = eng.queries("How often should I water tomatoes on a balcony - and what do deep watering and drainage really mean?")
        self.assertEqual(qs[0], "How often should I water tomatoes on a balcony - and what do deep watering and drainage really mean?")
        # Query ladder: raw question + focused content-word windows (6, 3, 2).
        self.assertLessEqual(len(qs), 4)
        self.assertEqual(len(qs), len(set(q.lower() for q in qs)))
        words = qs[1].lower().split()
        for w in ("how", "often", "should", "i", "really", "mean"):
            self.assertNotIn(w, words)
        for w in ("water", "tomatoes", "balcony", "drainage"):
            self.assertIn(w, words)
        self.assertEqual(qs[1].lower().split(), "water tomatoes balcony deep watering drainage".split())


class FallbackWording(unittest.TestCase):
    def test_default_is_labeled_source_preview(self):
        a = Engine.fallback_answer([{"n": 1, "text": "A refund passage."}])
        self.assertIn("source preview, not a model answer", a)
        self.assertIn("did not return an answer", a)

    def test_missing_key_wording_points_to_configuration(self):
        a = Engine.fallback_answer([{"n": 1, "text": "A refund passage."}], why=_NO_KEY_WHY)
        self.assertIn("no API key saved yet", a)
        self.assertIn("Configuration", a)
        self.assertIn("not a model answer", a)

    def test_excerpt_window_shows_matching_span(self):
        # Live demo 2026-10-25: head truncation hid the uploaded notes'
        # hands/teeth span behind the chunk's mode-collapse intro.
        intro = "Mode collapse in diffusion models. " + ("Filler discussion of training dynamics and loss curves. " * 8)
        span = "Hands and fine structure: malformed hands and teeth appear when fine detail is under-modeled."
        text = intro + span + " " + ("Trailing notes on exposure bias. " * 6)
        a = Engine.fallback_answer([{"n": 1, "text": text}], question="Why do diffusion models generate malformed hands and teeth?")
        self.assertIn("malformed hands and teeth", a)
        self.assertNotIn("Mode collapse in diffusion models.", a.split("\n")[-1][:60])
        self.assertIn("...", a)

    def test_definition_preview_leads_with_exact_subject_and_its_definition(self):
        # A source-only "What is a meteor?" preview should lead with the
        # astronomy article and its definition, even when an unrelated
        # parenthetical homonym arrived first from the connector.
        rows = [
            {"n": 1, "title": "Meteor (missile)", "text": "The Meteor is an air-to-air missile."},
            {"n": 2, "title": "Meteor", "text": "A meteor, colloquially a shooting star, is a glowing streak caused when a meteoroid enters Earth's atmosphere. " + ("Further discussion of meteor observations. " * 12)},
            {"n": 3, "title": "Meteor (film)", "text": "Meteor is a 1979 science-fiction film."},
        ]
        answer = Engine.fallback_answer(rows, question="What is a meteor?")
        self.assertIn("A meteor, colloquially a shooting star", answer)
        self.assertIn("[2]", answer)
        self.assertNotIn("air-to-air missile", answer)
        self.assertNotIn("science-fiction film", answer)

    def test_named_planet_definition_excludes_disambiguation_homonyms(self):
        rows = [
            {"n": 1, "title": "Mars (disambiguation)", "text": "Mars can refer to the planet, a god, a candy company, or a city."},
            {"n": 2, "title": "Mars", "text": "Mars is the fourth planet from the Sun. Its surface is red because of iron minerals in the soil. " + ("Mars has a thin atmosphere. " * 14)},
            {"n": 3, "title": "Mars, Incorporated", "text": "Mars, Incorporated is an American multinational manufacturer of confectionery."},
        ]
        answer = Engine.fallback_answer(rows, question="What is Mars?")
        self.assertIn("Mars is the fourth planet from the Sun", answer)
        self.assertIn("[2]", answer)
        self.assertNotIn("candy company", answer)
        self.assertNotIn("manufacturer of confectionery", answer)

    def test_source_only_definition_preview_uses_exact_subject_page(self):
        evidence = [
            {"n": 1, "title": "Meteor (missile)", "text": "The Meteor is an air-to-air missile."},
            {"n": 2, "title": "Meteor", "text": "A meteor is a glowing streak in Earth's atmosphere."},
            {"n": 3, "title": "Meteor (film)", "text": "Meteor is a science-fiction film."},
        ]
        answer = Engine.__new__(Engine).source_preview(evidence, "What is a meteor?")
        self.assertIn("Source [2]: Meteor", answer)
        self.assertNotIn("Source [1]: Meteor (missile)", answer)
        self.assertNotIn("Source [3]: Meteor (film)", answer)

    def test_excerpt_window_prefers_rare_distinctive_terms(self):
        # Local R1 regression 2026-10-25: raw hit counts let ubiquitous terms
        # ("diffusion", "models" - repeated across the whole document) outvote
        # the single distinctive cluster ("hands", "teeth", "malformed"), so the
        # displayed window opened on the document head again.
        text = (
            "Diffusion models and diffusion sampling. Diffusion models fail when diffusion training is wrong. "
            "Mode collapse in diffusion models: the model loses diversity. "
            + ("More diffusion models discussion of training dynamics and loss curves. " * 6)
            + "Hands and fine structure: human hands, teeth and text remain hard, so fine anatomy emerges malformed. "
            + ("Trailing notes on exposure bias. " * 4))
        a = Engine.fallback_answer([{"n": 1, "text": text}], question="Why do diffusion models generate malformed hands and teeth?")
        self.assertIn("hands, teeth and text remain hard", a)
        self.assertNotIn("Diffusion models and diffusion sampling.", a.split("- ", 1)[1][:60])

    def test_excerpt_window_completes_cliff_sentence(self):
        # Hosted R2 2026-10-25: the window cut mid-clause at "...a significant
        # proportion of", stranding the reader right before the resistance span.
        text = (
            "CAR-T cell therapy for r/r diffuse large B-cell lymphoma (DLBCL): CD19-targeted CAR-T cell therapy is approved "
            "in second-line and post-second-line settings, achieving substantial clinical responses in selected B-cell "
            "leukemia/lymphoma subgroups. Nevertheless, a significant proportion of patients experience primary resistance "
            "or relapse after an initial response. " + ("Additional mechanism detail follows. " * 8))
        a = Engine.fallback_answer([{"n": 1, "text": text}], question="What mechanisms drive CAR-T therapy resistance and relapse in diffuse large B-cell lymphoma?")
        self.assertIn("primary resistance or relapse after an initial response.", a)
        self.assertNotIn("proportion of...", a)

    def test_excerpt_window_without_match_keeps_head(self):
        text = "Unrelated content. " * 40
        a = Engine.fallback_answer([{"n": 1, "text": text}], question="What is photosynthesis?")
        self.assertTrue(a.split("- ", 1)[1].startswith("Unrelated content."))

    def test_no_question_keeps_old_truncation(self):
        text = "A passage. " * 60
        a = Engine.fallback_answer([{"n": 1, "text": text}])
        self.assertIn("...", a)

    def test_no_key_error_shape(self):
        e = providers.ProviderError("No API key yet. Paste one under Model, Save key, or set the OPENAI_API_KEY environment variable.", 401)
        self.assertTrue(str(e).startswith("No API key yet"))
        self.assertEqual(e.code, 401)



if __name__ == "__main__":
    unittest.main()


class QueryLadder(unittest.TestCase):
    def engine(self):
        from chatify.store import Store
        from chatify import schema
        cfg = schema.validate({'sources': [{'id': 'wikipedia', 'type': 'wikipedia', 'label': 'Wikipedia', 'lang': 'en'}]})
        return Engine(cfg, Store(':memory:'))

    def test_ladder_emits_focused_heads(self):
        # Regression for the 2026-10-24 live recall hole: "How long does a vegetable
        # stir fry take on a weeknight?" only searched the raw question and a noisy
        # 6-word window, both of which Wikipedia answers with popular junk; the
        # content-word head "vegetable stir fry" finds "Stir frying".
        qs = self.engine().queries("How long does a vegetable stir fry take on a weeknight?")
        self.assertEqual(qs[0], "How long does a vegetable stir fry take on a weeknight?")
        self.assertIn("vegetable stir fry", qs)
        self.assertIn("vegetable stir", qs)
        self.assertLessEqual(len(qs), 4)
        self.assertNotIn("weeknight", " ".join(qs[1:]))

    def test_ladder_dedups_and_keeps_raw_first(self):
        qs = self.engine().queries("Tomato?")
        self.assertEqual(qs[0], "Tomato?")
        self.assertEqual(len(qs), len(set(q.lower() for q in qs)))

    def test_no_search_sources_keeps_single_query(self):
        from chatify.store import Store
        from chatify import schema
        cfg = schema.validate({'sources': [{'id': 'docs', 'type': 'local_files', 'label': 'Docs', 'path': 'docs'}]})
        e = Engine(cfg, Store(':memory:'))
        self.assertEqual(e.queries("How long does a stir fry take?"), ["How long does a stir fry take?"])

    def test_gate_keeps_stir_frying_for_stir_fry_question(self):
        q = "How long does a vegetable stir fry take on a weeknight?"
        good = ev(1, "Stir frying", "Stir frying is a Chinese cooking technique in which vegetables are fried in a small amount of very hot oil while being stirred in a wok.")
        junk = ev(2, "List of America's Test Kitchen episodes", "Episodes of an American cooking show.")
        out = relevance_gate(q, [junk, good])
        self.assertEqual([e["title"] for e in out], ["Stir frying"])

class QuestionCheckNoKey(unittest.TestCase):
    def engine(self):
        from chatify.store import Store
        from chatify import schema
        cfg = schema.validate({'sources': [{'id': 'wikipedia', 'type': 'wikipedia', 'label': 'Wikipedia', 'lang': 'en'}],
                               'provider': {'type': 'openai', 'model': 'gpt-4o-mini', 'api_key_env': 'CC_TEST_MISSING_KEY_ENV'}})
        e = Engine(cfg, Store(':memory:'))
        e.prompts._d = {'on': {'question_check': True}, 'text': {}}
        return e

    def test_no_key_skips_stage_instead_of_blocking_turn(self):
        # Regression for 2026-10-24 live failure: a no-key app with question_check
        # enabled answered EVERY question with "No evidence found" because the
        # stage's ProviderError became a blocking message before retrieval ran.
        self.assertEqual(self.engine().check_question("How long does a vegetable stir fry take?"), "")

    def test_other_provider_errors_still_surface(self):
        e = self.engine()
        def boom(messages):
            raise providers.ProviderError("model overloaded", 500)
        e.provider.complete = boom
        self.assertIn("could not be completed", e.check_question("q"))


class MultilingualAndNumericGate(unittest.TestCase):
    """Live demo 2026-10-25: a Hindi lunch question with "₹200" was answered with
    MRSA child-care, sinus surgery and PHACE papers as "most relevant passages".
    Two escapes made it possible: "200" counted as topical vocabulary and matched
    the abstracts' numbers, and non-Latin question text gave the gate no readable
    stems, so everything passed through."""

    JUNK = [ev(1, "MRSA in child care centers", "Children attending child care centers are at increased risk for infections; nasal colonization preceded infection in 200 children."),
            ev(2, "Failed endoscopic sinus surgery", "Functional endoscopic sinus surgery is performed 200,000 times annually in the United States."),
            ev(3, "PHACE syndrome review", "More than 200 cases have been reported of PHACE syndrome.")]

    def test_numbers_alone_never_establish_topical_overlap(self):
        q = "What healthy lunch can I cook in 200 rupees?"
        self.assertEqual(relevance_gate(q, self.JUNK), [])

    def test_mixed_hindi_english_question_gated_on_english_only(self):
        q = "सप्ताह के दिनों के lunch के लिए कौन से आसान व्यंजन अच्छे हैं? ₹200 में क्या बन सकता है?"
        self.assertEqual(relevance_gate(q, self.JUNK), [])
        good = ev(4, "Lunch meal planning", "Weekday lunch planning on a budget: simple lunch dishes and approximate costs.")
        self.assertEqual([e["title"] for e in relevance_gate(q, self.JUNK + [good])], ["Lunch meal planning"])

    def test_pure_non_latin_question_cannot_pass_everything_through(self):
        self.assertEqual(relevance_gate("कौन से आसान व्यंजन अच्छे हैं?", self.JUNK), [])

    def test_punctuation_only_question_still_passes_through(self):
        # No lexical content at all: the pre-existing behavior for "???".
        self.assertEqual(len(relevance_gate("???", self.JUNK)), 3)

    def test_digit_tokens_are_not_gate_stems(self):
        self.assertNotIn("200", _gate_stems("200 rupees 100 grams"))
        self.assertIn("rupees", _gate_stems("200 rupees"))


class EnglishSpecificityGate(unittest.TestCase):
    """Live demo 2026-10-25, English edition of the shallow-gate defect: an
    AI-trial-design paper was cited for a CAR-T lymphoma question and a
    statistical-physics umbrella-sampling paper for a diffusion-sampling
    question. Generic academic words (recent/main/methods) and variant
    double-counting let a single shared word pass the floor."""

    CART_Q = "What are the main findings of recent trials on CAR-T cell therapy in lymphoma?"
    B_ALL = ev(1, "Immunotherapy in B-Cell Acute Lymphoblastic Leukemia", "In recent years, immunotherapy has been increasingly incorporated into the clinical care of both pediatric and adult patients with B-cell acute lymphoblastic leukemia (B-ALL) to improve outcomes. Four main categories of immunotherapies are used in B-ALL.")
    CRC = ev(2, "Immunotherapy for colorectal cancer", "Colorectal cancer is the third most common cancer and the second most lethal cancer in the world. The treatment of this complex disease is mainly based on traditional treatments, including surgery, radiotherapy, and chemotherapy.")
    AI_TRIAL = ev(3, "Artificial Intelligence for Clinical Trial Design", "Clinical trials consume the latter half of the 10 to 15 year development cycle for bringing a single new drug to market. Hence, a failed trial sinks the investment into the trial itself.")
    CART_REAL = ev(4, "CAR-T cell therapy in relapsed lymphoma: trial results", "Recent trials of CAR-T cell therapy in lymphoma report durable remissions. We review the main findings across pivotal trials of CAR-T cell therapy in relapsed and refractory lymphoma.")

    def test_generic_overlap_alone_is_not_evidence(self):
        self.assertEqual(relevance_gate(self.CART_Q, [self.B_ALL, self.CRC, self.AI_TRIAL]), [])

    def test_real_cart_evidence_kept_broad_papers_dropped(self):
        out = relevance_gate(self.CART_Q, [self.B_ALL, self.CRC, self.AI_TRIAL, self.CART_REAL])
        self.assertEqual([e["title"] for e in out], ["CAR-T cell therapy in relapsed lymphoma: trial results"])

    def test_one_shared_word_counts_once_despite_inflections(self):
        # "trials" matching "trials" is one shared word, not trial+trials.
        out = relevance_gate(self.CART_Q, [self.AI_TRIAL])
        self.assertEqual(out, [])

    def test_same_word_family_different_field_dropped(self):
        q = "What sampling methods improve diffusion model image quality?"
        survey = ev(5, "Text-to-image Diffusion Models in Generative AI: A Survey", "This survey reviews the progress of diffusion models in generating images from text, i.e. text-to-image diffusion models, and how diffusion models work for image synthesis.")
        umbrella = ev(6, "Umbrella sampling: a powerful method to sample tails of distributions", "We present the umbrella sampling (US) technique and show that it can be used to sample extremely low probability areas of the posterior distribution required in statistical analyses of data.")
        self.assertEqual([e["title"] for e in relevance_gate(q, [survey, umbrella])], ["Text-to-image Diffusion Models in Generative AI: A Survey"])

    def test_most_on_question_passage_leads(self):
        # Live demo 2026-10-25: retrieval order led the preview with a broad
        # review whose excerpt did not establish the asked trial findings.
        out = relevance_gate(self.CART_Q, [self.B_ALL, self.CRC, self.AI_TRIAL, self.CART_REAL])
        self.assertTrue(out[0]["title"].startswith("CAR-T cell therapy in relapsed lymphoma"))


class DiscriminatingWordGate(unittest.TestCase):
    """Live demo 2026-10-25: a "CAR-T TREK" efficacy overview (treatment success,
    no resistance/relapse content) displayed as evidence for a CAR-T
    resistance-and-relapse mechanisms question because it passed the count floor
    on words EVERY CAR-T candidate shares (car/cell/therapy/lymphoma)."""
    Q = "What mechanisms drive CAR-T therapy resistance and relapse in diffuse large B-cell lymphoma?"
    RESIST = ev(1, "Research progress on resistance mechanisms to CAR-T in DLBCL",
                "This review covers resistance mechanisms and relapse after CAR-T therapy in lymphoma.")
    TREK = ev(2, "CAR-T TREK through the lymphoma universe",
              "CAR-T cell therapy has transformed the treatment of lymphoma, with high remission rates and durable success across pivotal studies.")
    TME = ev(3, "TME impact on CD19 CAR-T efficacy in large B-cell lymphoma",
             "The tumor microenvironment limits CAR-T cell therapy in large B-cell lymphoma and promotes resistance.")
    GENERIC = ev(4, "CAR-T cell therapy outcomes in lymphoma",
                 "CAR-T cell therapy in lymphoma: outcomes and follow-up.")

    def test_ubiquitous_only_matches_dropped(self):
        out = relevance_gate(self.Q, [self.TREK, self.RESIST, self.TME, self.GENERIC])
        titles = [e["title"] for e in out]
        self.assertNotIn("CAR-T TREK through the lymphoma universe", titles)
        self.assertNotIn("CAR-T cell therapy outcomes in lymphoma", titles)
        self.assertIn("Research progress on resistance mechanisms to CAR-T in DLBCL", titles)
        self.assertIn("TME impact on CD19 CAR-T efficacy in large B-cell lymphoma", titles)

    def test_most_specific_passage_leads(self):
        out = relevance_gate(self.Q, [self.TREK, self.TME, self.RESIST])
        self.assertTrue(out[0]["title"].startswith("Research progress on resistance mechanisms"))

    def test_rule_inert_without_discriminating_coverage(self):
        # When no candidate covers any discriminating word, the rule must not
        # empty the list: the count floor alone decides (old behavior).
        a = ev(5, "CAR-T cell therapy in lymphoma: part one", "CAR-T cell therapy in lymphoma, first part.")
        b = ev(6, "CAR-T cell therapy in lymphoma: part two", "CAR-T cell therapy in lymphoma, second part.")
        c = ev(7, "CAR-T cell therapy in lymphoma: part three", "CAR-T cell therapy in lymphoma, third part.")
        out = relevance_gate("What is CAR-T cell therapy in lymphoma?", [a, b, c])
        self.assertEqual(len(out), 3)


class RetrieveOrdering(unittest.TestCase):
    """End-to-end ordering through Engine.retrieve: the gate's most-on-question-first
    order must survive to the answer (live demo 2026-10-25: a blanket score re-sort
    after the gate put the Holy Roman Empire lead above Gibbon's Decline and Fall
    for "main causes of the fall of the Roman Empire")."""

    Q = "What were the main causes of the fall of the Roman Empire?"
    HOLY = {"id": "1", "title": "Holy Roman Empire", "source": "w", "score": 0.95, "url": "u1",
            "authors": [], "year": "", "venue": "",
            "text": "The Holy Roman Empire was a polity comprising much of Central Europe and Western Europe, headed by the Holy Roman Emperor and characterized by a decentralized political structure."}
    GIBBON = {"id": "3", "title": "The History of the Decline and Fall of the Roman Empire", "source": "w", "score": 0.5, "url": "u3",
              "authors": [], "year": "", "venue": "",
              "text": "The History of the Decline and Fall of the Roman Empire is a six-volume work by the English historian Edward Gibbon covering the peak and fall of the Roman Empire."}

    def _engine(self, sources, connectors):
        from chatify import schema
        from chatify.store import Store
        import os
        app = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "apps", "minimal", "app.yaml")
        cfg = schema.load(app)
        cfg["sources"] = sources
        cfg["retrieval"]["min_score"] = 0.0
        cfg["retrieval"]["cache_ttl"] = 0
        e = Engine(cfg, Store(":memory:"))
        e.connectors = connectors
        return e

    def test_pure_search_keeps_gate_order(self):
        class W:
            def search(self, q, k):
                return [dict(RetrieveOrdering.HOLY), dict(RetrieveOrdering.GIBBON)]
        e = self._engine([{"id": "w", "type": "wikipedia", "label": "W"}], {"w": W()})
        found, _ = e.retrieve(self.Q)
        self.assertEqual([f["title"] for f in found],
                         ["The History of the Decline and Fall of the Roman Empire", "Holy Roman Empire"])

    def test_mixed_corpus_keeps_score_order(self):
        own_hit = {"id": "9", "title": "Owner notes on Rome", "source": "loc", "score": 0.99, "url": "u9",
                   "authors": [], "year": "", "venue": "", "text": "My notes on the fall of the Roman Empire and its causes."}
        class W:
            def search(self, q, k):
                return [dict(RetrieveOrdering.HOLY), dict(RetrieveOrdering.GIBBON)]
        class L:
            def search(self, q, k):
                return [own_hit]
        e = self._engine([{"id": "w", "type": "wikipedia", "label": "W"}, {"id": "loc", "type": "local_files", "label": "L"}],
                         {"w": W(), "loc": L()})
        found, _ = e.retrieve(self.Q)
        self.assertEqual(found[0]["title"], "Owner notes on Rome")


class OwnerCorpusGating(unittest.TestCase):
    """Local R1 regression 2026-10-25: an upload's text-alignment chunk displayed
    for "Why do diffusion models generate malformed hands and teeth?" on BM25
    rank alone - provenance is not relevance. The gate now applies to owner
    corpora too; an on-question chunk still leads."""
    Q = "Why do diffusion models generate malformed hands and teeth?"
    HANDS = {"id": "0", "title": "diffusion-notes.md", "source": "loc", "score": 0.9, "url": "u0",
             "authors": [], "year": "", "venue": "",
             "text": "Failure modes in diffusion image models. Diffusion models fail in characteristic ways. "
                     "Mode collapse and loss of diversity: samples cluster around a few modes. "
                     "Hands and fine structure: human hands, teeth and text remain hard, fine anatomy emerges malformed."}
    ALIGN = {"id": "1", "title": "diffusion-notes.md", "source": "loc", "score": 0.8, "url": "u1",
             "authors": [], "year": "", "venue": "",
             "text": "Text alignment failures. The text encoder compresses long prompts; attributes get swapped "
                     "between objects (a red cube and blue sphere become a blue cube and red sphere)."}

    def _engine(self):
        from chatify import schema
        from chatify.store import Store
        import os
        app = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "apps", "minimal", "app.yaml")
        cfg = schema.load(app)
        cfg["sources"] = [{"id": "loc", "type": "local_files", "label": "Docs"}]
        cfg["retrieval"]["min_score"] = 0.0
        cfg["retrieval"]["cache_ttl"] = 0
        hits = self.HITS
        class L:
            def search(self, q, k):
                return [dict(h) for h in hits]
        e = Engine(cfg, Store(":memory:"))
        e.connectors = {"loc": L()}
        return e

    HITS = [HANDS, ALIGN]

    def test_off_question_upload_chunk_dropped(self):
        found, _ = self._engine().retrieve(self.Q)
        texts = [f["text"] for f in found]
        self.assertTrue(any("hands, teeth" in t for t in texts))
        self.assertFalse(any("Text alignment failures" in t for t in texts))

    def test_owner_chunk_without_question_overlap_does_not_display(self):
        out = relevance_gate(self.Q, [dict(self.HANDS), dict(self.ALIGN)])
        self.assertEqual([e["id"] for e in out], ["0"])


class AcronymAnchorCoverage(unittest.TestCase):
    """Local R3 regression 2026-10-25: a JWST-anchored PHANGS star-cluster paper
    (nearby galaxies) displayed for an early-galaxy-formation question. Carrying
    the anchor alone is not the question's intent: with at least two anchored
    passages covering a strict majority of the remaining topical words, require
    that coverage."""
    Q = "What have the latest JWST observations revealed about early galaxy formation?"
    ABUND = ev(1, "Super-early massive galaxies revealed by JWST",
               "JWST revealed an unexpected abundance of super-early massive galaxies; early galaxy formation at z>10.")
    TENSION = ev(2, "JWST high redshift galaxy observations in tension",
                 "Early galaxy formation measured by JWST at high redshift challenges models of early galaxies.")
    PHANGS = ev(3, "PHANGS-JWST star clusters",
                "JWST images reveal star cluster formation in nearby galaxy bars, triggered by gas streamers.")

    def test_anchored_but_off_intent_dropped(self):
        out = relevance_gate(self.Q, [self.PHANGS, self.ABUND, self.TENSION])
        titles = [e["title"] for e in out]
        self.assertNotIn("PHANGS-JWST star clusters", titles)
        self.assertIn("Super-early massive galaxies revealed by JWST", titles)
        self.assertIn("JWST high redshift galaxy observations in tension", titles)

    def test_coverage_rule_inert_without_two_full_matches(self):
        # Only one passage meets the majority bar: the signal is too thin to
        # filter on, so the anchor rule alone decides.
        other = ev(4, "JWST galaxy survey",
                   "JWST galaxy survey first light: galaxy catalogs and galaxy selection.")
        out = relevance_gate(self.Q, [self.ABUND, self.PHANGS, other])
        self.assertTrue(any("PHANGS" in e["title"] for e in out))


class FreshnessQualification(unittest.TestCase):
    """Live demo 2026-10-25: a 2026 'latest JWST' question was answered from
    2022-2023 passages with no freshness qualification - a substantive answer
    limitation even without fabricated dates."""

    def test_recency_question_states_newest_source_year(self):
        evs = [{"n": 1, "text": "A passage.", "year": "2022"}, {"n": 2, "text": "B passage.", "year": "2023"}]
        a = Engine.fallback_answer(evs, question="What have the latest JWST observations revealed?")
        self.assertIn("the newest dated source found for this question is from 2023", a)
        # The year is a bound on what retrieval returned, not a claim of freshest
        # available information, and it never satisfies a latest-2026 ask by itself.
        self.assertIn("newer information may exist that these sources do not cover", a)

    def test_mixed_dated_and_undated_sources_are_explicit(self):
        evs = [{"n": 1, "text": "A passage.", "year": "2023"}, {"n": 2, "text": "B passage."}]
        a = Engine.fallback_answer(evs, question="What are the newest findings on CAR-T resistance?")
        self.assertIn("newest dated source found for this question is from 2023", a)
        self.assertIn("1 of the 2 sources for this answer carries no date at all", a)

    def test_non_recency_question_has_no_freshness_line(self):
        a = Engine.fallback_answer([{"n": 1, "text": "A passage.", "year": "2023"}], question="What is CAR-T therapy?")
        self.assertNotIn("Freshness:", a)

    def test_recency_without_dates_says_so(self):
        a = Engine.fallback_answer([{"n": 1, "text": "A passage."}], question="What is the current best treatment?")
        self.assertIn("show no dates", a)


class AcronymAnchorGate(unittest.TestCase):
    """Live demo 2026-10-25: Wikipedia's Stephan's Quintet (a nearby galaxy
    group) displayed for "What have the latest JWST observations revealed about
    early galaxy formation?" - it shared every generic context word
    (observations/revealed/early/galaxy/formation) but not the JWST anchor."""
    Q = "What have the latest JWST observations revealed about early galaxy formation?"
    QUINTET = ev(1, "Stephan's Quintet",
                 "Four of the five galaxies in Stephan's Quintet form a physical association. "
                 "Radio observations in the early 1970s revealed a filament of emission; star formation is occurring.")
    ABUND = ev(2, "Super-early massive galaxies revealed by JWST",
               "JWST observations revealed an abundance of early galaxy formation candidates at z>10.")
    REVIEW = ev(3, "How JWST is revolutionizing early galaxy formation",
                "The James Webb Space Telescope (JWST) revealed early galaxy formation in new detail.")

    def test_anchorless_context_match_dropped(self):
        out = relevance_gate(self.Q, [self.QUINTET, self.ABUND, self.REVIEW])
        titles = [e["title"] for e in out]
        self.assertNotIn("Stephan's Quintet", titles)
        self.assertIn("Super-early massive galaxies revealed by JWST", titles)
        self.assertIn("How JWST is revolutionizing early galaxy formation", titles)

    def test_anchor_rule_inert_when_retrieval_lacks_anchor(self):
        # Fewer than two kept passages carry the anchor: no anchor signal, the
        # count floor alone decides and nothing extra is dropped.
        other = ev(4, "Galaxy formation overview",
                   "Early galaxy formation revealed by deep observations of galaxies.")
        out = relevance_gate(self.Q, [self.QUINTET, self.ABUND, other])
        self.assertTrue(any("Stephan" in e["title"] or "overview" in e["title"] for e in out))

    def test_no_anchor_question_unchanged(self):
        a = ev(5, "Stir frying", "Stir frying technique for vegetables in a wok.")
        b = ev(6, "Wok hei", "The wok hei flavour in stir frying comes from high heat.")
        out = relevance_gate("How do I stir fry vegetables in a wok?", [a, b])
        self.assertEqual(len(out), 2)


class DiscriminatingWordGuards(unittest.TestCase):
    """The ubiquitous-only drop must never exclude legitimate passages when the
    candidate set is too small for document frequency to mean anything, or when
    a symptom-style question has a single distinctive word."""

    def test_two_candidates_rule_inert(self):
        q = DiscriminatingWordGate.Q
        generic = DiscriminatingWordGate.GENERIC
        resist = DiscriminatingWordGate.RESIST
        out = relevance_gate(q, [generic, resist])
        # df over two candidates is noise: the generic outcomes paper keeps its
        # floor-passing place next to the on-question one.
        self.assertEqual({e["title"] for e in out}, {generic["title"], resist["title"]})

    def test_symptom_query_single_distinctive_word_keeps_common_word_passage(self):
        q = "What causes fever and headache in children?"
        peds = ev(1, "Fever in children", "Fever and headache in children are most often caused by viral infections; serious causes are rare.")
        migraine = ev(2, "Migraine overview", "Migraine is a neurological disease characterized by recurrent headache attacks.")
        vaccine = ev(3, "Vaccine schedule", "The routine immunization schedule for children and adolescents.")
        out = relevance_gate(q, [migraine, vaccine, peds])
        # Only "fever" is discriminating here; with fewer than two covered
        # discriminating words the rule stays inert and the best passage -
        # matching only domain-common words - correctly survives and leads.
        self.assertEqual([e["title"] for e in out], ["Fever in children"])

    def test_rule_only_drops_when_better_coverage_exists(self):
        # A common-word-only passage is dropped only when at least two
        # discriminating question words are actually covered by other
        # candidates - never when it is the best available evidence.
        q = DiscriminatingWordGate.Q
        a = ev(5, "CAR-T cell therapy in lymphoma: one", "CAR-T cell therapy in lymphoma, part one.")
        b = ev(6, "CAR-T cell therapy in lymphoma: two", "CAR-T cell therapy in lymphoma, part two.")
        c = ev(7, "CAR-T cell therapy in lymphoma: three", "CAR-T cell therapy in lymphoma, part three.")
        out = relevance_gate(q, [a, b, c])
        self.assertEqual(len(out), 3)
