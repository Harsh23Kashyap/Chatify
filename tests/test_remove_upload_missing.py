import unittest
from chatify.store import Store

class RemoveUploadMissing(unittest.TestCase):
    def test_removing_missing_upload_is_not_success(self):
        s = Store(':memory:')
        with self.assertRaises(PermissionError):
            s.delete_upload('owner', 'no-such-upload')
    def test_removing_other_owners_upload_is_not_success_and_keeps_it(self):
        s = Store(':memory:')
        ident = s.add_upload('owner', 'Doc', 'text')
        with self.assertRaises(PermissionError):
            s.delete_upload('someone-else', ident)
        self.assertEqual([u['id'] for u in s.uploads('owner')], [ident])
    def test_removing_real_upload_still_works(self):
        s = Store(':memory:')
        ident = s.add_upload('owner', 'Doc', 'text')
        s.delete_upload('owner', ident)
        self.assertEqual(s.uploads('owner'), [])
