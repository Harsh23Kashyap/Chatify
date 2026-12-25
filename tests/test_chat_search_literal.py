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
