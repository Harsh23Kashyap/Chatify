import unittest

from chatify import quake_contract as q


def evidence(*events):
    out = []
    for i, (title, mag, depth, status, iso) in enumerate(events, 1):
        text = ('USGS event us%s: %s. Origin time (UTC): %s. Magnitude: %s (mww). '
                'Review status: %s. Longitude: 1.0, latitude: 2.0, depth km: %s. '
                'Feed generated (UTC): 2026-12-22T14:20:00+00:00. Scope: catalog M4.5+ '
                'past-day feed, not all earthquakes.' % (i, title, iso, mag, status, depth))
        out.append({'id': 'us%s' % i, 'title': title, 'text': text, 'n': i,
                    'source': 'usgs-earthquakes', 'url': 'https://earthquake.usgs.gov/earthquakes/eventpage/us%s' % i})
    return out


class Tests(unittest.TestCase):
    def test_one_line_per_event_with_readable_time(self):
        ev = evidence(("M 4.5 - 203 km ESE of Ust'-Kamchatsk Staryy, Russia", 4.5, 10.0, 'reviewed', '2026-12-22T11:33:18.465000+00:00'),
                      ('M 5.0 - 111 km SW of Bandar Lampung, Indonesia', 5.0, 35.2, 'automatic', '2026-12-22T09:30:13.456000+00:00'))
        answer, status = q.synthesize(ev)
        self.assertEqual(status, 'ok')
        lines = [l for l in answer.splitlines() if l.startswith('- ')]
        self.assertEqual(len(lines), 2, answer)
        self.assertIn('M4.5', lines[1])
        self.assertIn('10 km deep', lines[1])
        self.assertIn('reviewed', lines[1])
        self.assertIn('11:33 UTC on 22 Dec 2026', lines[1])
        self.assertIn('[1]', lines[1])
        self.assertIn('M5', lines[0])
        self.assertIn('[2]', lines[0])
        # Oldest first, and no raw ISO timestamp anywhere in the answer.
        self.assertTrue(lines[0].startswith('- 111 km SW of Bandar Lampung'))
        self.assertNotIn('T09:30', answer)
        self.assertNotIn('+00:00', answer)
        self.assertNotIn('An earthquake of magnitude', answer)

    def test_feed_scope_is_stated_once(self):
        answer, _ = q.synthesize(evidence(('M 4.6 - Somewhere', 4.6, 8.0, 'reviewed', '2026-12-22T01:02:03+00:00')))
        self.assertEqual(answer.count('past-day feed'), 1)
        self.assertIn('Not an emergency alert, prediction or safety assessment', answer)

    def test_requested_table_keeps_event_rows_and_citations(self):
        ev = evidence(('M 4.6 - Somewhere | near ridge', 4.6, 8.0, 'reviewed', '2026-12-22T01:02:03+00:00'),
                      ('M 4.7 - Another place', 4.7, 12.0, 'automatic', '2026-12-22T03:04:05+00:00'))
        answer, status = q.synthesize(ev, 'List the latest records in a table with location, magnitude, depth and UTC time.')
        self.assertEqual(status, 'ok')
        self.assertIn('| Place | Magnitude | Depth | Review status | Event time (UTC) |', answer)
        self.assertIn('Somewhere \\| near ridge | M4.6 | 8.0 km | reviewed | 01:02 UTC on 22 Dec 2026 | [1]', answer)
        self.assertIn('Another place | M4.7 | 12.0 km | automatic | 03:04 UTC on 22 Dec 2026 | [2]', answer)
        self.assertEqual(sum(line.startswith('| ---') for line in answer.splitlines()), 1)

    def test_missing_fields_are_left_out_not_guessed(self):
        ev = evidence(('M 4.7 - A place', 4.7, 12.0, '', '2026-12-22T03:04:05+00:00'))
        ev[0]['text'] = ev[0]['text'].replace('Review status: .', 'Review status: .')
        answer, _ = q.synthesize(ev)
        line = [l for l in answer.splitlines() if l.startswith('- ')][0]
        self.assertNotIn('automatic', line)
        self.assertNotIn('reviewed', line)
        self.assertIn('12 km deep', line)

    def test_other_sources_are_not_claimed(self):
        ev = evidence(('M 4.5 - A place', 4.5, 10.0, 'reviewed', '2026-12-22T01:00:00+00:00'))
        ev[0]['text'] = 'Wikipedia: an earthquake is the shaking of the surface of the Earth.'
        self.assertEqual(q.synthesize(ev), (None, None))
        self.assertEqual(q.synthesize([]), (None, None))


if __name__ == '__main__':
    unittest.main()
