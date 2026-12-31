import unittest

from chatify.pipeline import Engine
from chatify.recipe_contract import synthesize


EVIDENCE = [{
    "n": 1,
    "source": "recipes",
    "title": "Spaghetti alla Carbonara",
    "url": "https://www.themealdb.com/meal/52982",
    "text": (
        "Source consistency note: the ingredient card and method give different quantities. "
        "The card lists Spaghetti (ingredient card 320 g, method 350 g); "
        "Egg Yolks (ingredient card 6, method 3 large); "
        "Bacon (ingredient card 150 g, method 100 g). The source does not reconcile these amounts. "
        "Do not recommend following either field over the other.\n"
        "Ingredients:\n- 320g Spaghetti\n- 6 Egg Yolks\n- As required Salt\n"
        "- 150g Bacon\n- 50g Pecorino\n- As required Black Pepper\n"
        "Method: STEP 1 Put a large saucepan of water on to boil. STEP 2 Finely chop pancetta with garlic. "
        "Finely grate pecorino cheese and parmesan and mix them together. "
        "Beat the eggs. Combine the pasta off heat with the egg mixture. Add pasta water as needed. Serve immediately."
    ),
}]


class RecipeConflictContract(unittest.TestCase):
    def test_full_recipe_keeps_card_and_method_amounts_distinct(self):
        answer = synthesize("How do I make spaghetti carbonara?", EVIDENCE)
        self.assertIn("320 g on the ingredient card and 350 g in the method", answer)
        self.assertIn("6 on the ingredient card and 3 large in the method", answer)
        self.assertIn("150 g on the ingredient card and 100 g in the method", answer)
        self.assertIn("The source does not reconcile these differences.", answer)
        self.assertIn("The method describes boiling the pasta", answer)
        self.assertTrue(all(row["supported"] for row in Engine.ledger(answer, EVIDENCE)))

    def test_ingredient_followup_does_not_claim_to_have_shown_steps(self):
        answer = synthesize("What ingredients does it require?", EVIDENCE)
        self.assertIn("Ingredient-card measures", answer)
        self.assertNotIn("The method describes", answer)
        self.assertNotIn("follow the source's method", answer)
        self.assertTrue(all(row["supported"] for row in Engine.ledger(answer, EVIDENCE)))

    def test_other_sources_and_unflagged_recipes_keep_model_path(self):
        other = [{**EVIDENCE[0], "source": "wikipedia"}]
        clean = [{**EVIDENCE[0], "text": "Ingredients:\n- 320g Spaghetti\nMethod: Boil."}]
        self.assertEqual(synthesize("How do I make this?", other), "")
        self.assertEqual(synthesize("How do I make this?", clean), "")


if __name__ == "__main__":
    unittest.main()
