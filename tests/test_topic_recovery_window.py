"""A topic stays listed while its deleted chat can still be undone, then drops out."""
import time, unittest
from chatify import schema
from chatify.pipeline import Engine
from chatify.store import Store


class TopicRecoveryWindow(unittest.TestCase):
    def setUp(self):
        self.s = Engine(schema.validate({}), Store(':memory:')).store

    def listing(self):
        return {t['id']: t for t in self.s.topics('alice') if t.get('turns') or t.get('recoverable')}

    def test_untouched_topic_stays_hidden(self):
        topic = self.s.new_topic('alice', 'Stopped first question')
        self.assertNotIn(topic, self.listing())

    def test_topic_listed_while_its_deleted_chat_can_be_undone(self):
        chat = self.s.new_chat('alice')
        topic = self.s.new_topic('alice', 'Sample headlines')
        self.s.add_turn(chat, topic, 'q', 'q', 'a', [], [], 'standard')
        self.assertIn(topic, self.listing())
        self.s.delete_chat('alice', chat)
        rows = self.listing()
        self.assertIn(topic, rows)
        self.assertEqual(rows[topic]['turns'], 0)
        self.s.restore_chat('alice', chat)
        self.assertEqual(self.listing()[topic]['turns'], 1)

    def test_topic_drops_out_once_the_undo_window_passes(self):
        chat = self.s.new_chat('alice')
        topic = self.s.new_topic('alice', 'Old deletion')
        self.s.add_turn(chat, topic, 'q', 'q', 'a', [], [], 'standard')
        self.s.delete_chat('alice', chat)
        self.s.q('UPDATE chats SET deleted=? WHERE id=?', (time.time() - 120, chat), write=True)
        self.assertNotIn(topic, self.listing())
