import unittest
from chatify.store import Store

class RateExistingTurn(unittest.TestCase):
    def setUp(self):
        self.s = Store(':memory:')
        self.chat = self.s.new_chat('owner', 'Chat')
        self.topic = self.s.new_topic('owner', 'Topic')
        self.turn = self.s.add_turn(self.chat, self.topic, 'q', 'q', 'a', [], [], 'standard')
    def test_rating_missing_turn_is_not_saved(self):
        with self.assertRaises(PermissionError):
            self.s.rate('owner', 'no-such-turn', 1)
        self.assertEqual(self.s.stats('owner')['helpful'], 0)
    def test_rating_other_owners_turn_is_not_saved(self):
        with self.assertRaises(PermissionError):
            self.s.rate('someone-else', self.turn, 1)
        self.assertEqual(self.s.stats('someone-else')['helpful'], 0)
    def test_rating_deleted_turn_is_not_saved(self):
        self.s.delete_turn('owner', self.turn)
        with self.assertRaises(PermissionError):
            self.s.rate('owner', self.turn, 1)
    def test_rating_real_turn_still_works(self):
        self.assertEqual(self.s.rate('owner', self.turn, 1), 1)
        self.assertEqual(self.s.ratings('owner', self.chat), {self.turn: 1})
