import unittest
from chatify.store import Store

class ChatSearchLiteral(unittest.TestCase):
    def test_percent_and_underscore_are_literal(self):
        s = Store(':memory:')
        s.new_chat('owner', '100% coverage')
        s.new_chat('owner', 'plain chat')
        s.new_chat('owner', 'under_score')
        self.assertEqual([c['title'] for c in s.chats('owner', '%')], ['100% coverage'])
        self.assertEqual([c['title'] for c in s.chats('owner', '_')], ['under_score'])
        self.assertEqual(len(s.chats('owner', 'chat')), 1)

    def test_search_finds_saved_questions_and_answer_text(self):
        s = Store(':memory:')
        chat = s.new_chat('owner', 'Astronomy notes')
        topic = s.new_topic('owner', 'Mars')
        turn = s.add_turn(chat, topic, 'What is Mars?', 'What is Mars?',
                          'Mars is increasingly precise in the instrument measurements.', [], [], 'standard')
        self.assertEqual([c['id'] for c in s.chats('owner', 'increasingly precise')], [chat])
        self.assertEqual([c['id'] for c in s.chats('owner', 'what is mars')], [chat])
        self.assertEqual(s.chats('another-owner', 'increasingly precise'), [])
        s.delete_turn('owner', turn)
        self.assertEqual(s.chats('owner', 'increasingly precise'), [],
                         'search does not surface text from a deleted turn')
