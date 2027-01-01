import unittest

from chatify.pipeline import Engine
from chatify.space_contract import synthesize


EVIDENCE = [{
    "n": 1,
    "source": "reference",
    "document": "05-perseverance-2026-12-08.md",
    "title": "Perseverance science and sampling update",
    "text": (
        "This dated report says Perseverance is searching for signs of ancient microbial life and "
        "characterizing Mars’ climate and geography. During 2026 the rover explored terrain west of Jezero Crater’s rim that is more than 3.7 billion years old. "
        "At a location called Idubi, the team found igneous rocks and impact breccias, rock fragments fused during an impact. "
        "After collecting one rock core there, the team hoped to collect at least one more, though the hard rock made sampling difficult.\n\n"
        "Sample-tube status in this report\n- Exactly five (5) sample tubes were empty.\n"
        "- Exactly three (3) filled sample tubes remained unsealed.\n"
        "- The team kept tubes open so a sample with high astrobiological potential could be sealed promptly.\n\n"
        "The report explicitly gives both counts above. It does not say the three filled tubes were sealed. "
        "The report described continuing to collect rocks that were scientifically interesting."
    ),
}]


class PerseveranceContract(unittest.TestCase):
    def test_tube_count_answer_preserves_empty_and_unsealed_polarity(self):
        answer = synthesize("How many sample tubes were empty or unsealed?", EVIDENCE)
        self.assertIn("five sample tubes were empty", answer)
        self.assertIn("three filled sample tubes remained unsealed", answer)
        self.assertNotIn("three filled sample tubes were sealed", answer)
        self.assertTrue(all(row["supported"] for row in Engine.ledger(answer, EVIDENCE)))

    def test_study_question_uses_mission_passage(self):
        answer = synthesize("What is the Perseverance rover studying on Mars?", EVIDENCE)
        self.assertIn("searching for signs of ancient microbial life", answer)
        self.assertIn("characterizing Mars’ climate and geography", answer)
        self.assertTrue(all(row["supported"] for row in Engine.ledger(answer, EVIDENCE)))

    def test_sampling_followup_names_collected_material_and_plan(self):
        answer = synthesize("What samples is it collecting?", EVIDENCE)
        self.assertIn("igneous rocks and impact breccias", answer)
        self.assertIn("collected one rock core", answer)
        self.assertIn("hoped to collect at least one more", answer)
        self.assertTrue(all(row["supported"] for row in Engine.ledger(answer, EVIDENCE)))

    def test_unrelated_question_and_wrong_source_do_not_trigger_contract(self):
        self.assertEqual(synthesize("What is the launch date?", EVIDENCE), "")
        wrong = [{**EVIDENCE[0], "document": "other.md"}]
        self.assertEqual(synthesize("How many sample tubes were empty?", wrong), "")


if __name__ == "__main__":
    unittest.main()
