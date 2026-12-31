"""QuakeBrief answer contract.

The USGS feed evidence is structured, so the event list is built here instead
of asking a model to reformat it. Every event becomes one short line with the
place, magnitude, depth, review status and a readable UTC time, and each line
carries its own citation. Nothing is inferred: a field the feed did not supply
is left out rather than guessed.
"""
import datetime
import re

SOURCE = 'usgs-earthquakes'
MONTHS = ('Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec')


def _iso(value):
    try:
        return datetime.datetime.fromisoformat(str(value).replace('Z', '+00:00'))
    except (TypeError, ValueError):
        return None


def readable(value):
    """11:33 UTC on 22 Dec 2026, or '' when the time cannot be read."""
    stamp = _iso(value)
    if stamp is None:
        return ''
    return '%02d:%02d UTC on %d %s %d' % (stamp.hour, stamp.minute, stamp.day,
                                          MONTHS[stamp.month - 1], stamp.year)


def parse(evidence):
    """Return one dict per USGS event, oldest first, or None if this is not the feed."""
    if not evidence or any(not str(e.get('text') or '').startswith('USGS event ') for e in evidence):
        return None
    events = []
    for e in evidence:
        text = str(e.get('text') or '')
        if not text.startswith('USGS event '):
            return None
        def grab(pattern):
            m = re.search(pattern, text)
            return m.group(1).strip() if m else ''
        title = grab(r'^USGS event [^:]*: (.*?)\. Origin time')
        title = re.sub(r'^M\s*[\d.]+\s*-\s*', '', title)
        magnitude = grab(r'Magnitude: (-?\d+(?:\.\d+)?)')
        depth = grab(r'depth km: (-?\d+(?:\.\d+)?)')
        status = grab(r'Review status: ([^.]*)')
        events.append({
            'title': title, 'magnitude': magnitude, 'depth': depth,
            'status': status, 'time': grab(r'Origin time \(UTC\): ([^.]*)'),
            'feed': grab(r'Feed generated \(UTC\): ([^.]*)'), 'n': e.get('n'),
            'url': e.get('url') or '',
        })
    if not events:
        return None
    events.sort(key=lambda r: _iso(r['time']) or datetime.datetime.min.replace(tzinfo=datetime.timezone.utc))
    return events


def line(event):
    bits = []
    if event['magnitude']:
        try:
            bits.append('M%.1f' % float(event['magnitude']))
        except ValueError:
            bits.append('M%s' % event['magnitude'])
    if event['depth']:
        try:
            depth = ('%.1f' % float(event['depth'])).rstrip('0').rstrip('.')
            bits.append(depth + ' km deep')
        except ValueError:
            bits.append('%s km deep' % event['depth'])
    status = (event['status'] or '').lower()
    if status in ('reviewed', 'automatic'):
        bits.append(status)
    when = readable(event['time'])
    if when:
        bits.append(when)
    cite = ' [%s]' % event['n'] if event['n'] is not None else ''
    return '- %s - %s%s' % (event['title'] or 'USGS event', ', '.join(bits), cite)


def render(events, table=False):
    if not events:
        return ''
    first = events[0]
    head = 'USGS M4.5+ past-day feed'
    when = readable(first['feed'])
    if when:
        head += ', generated %s' % when
    head += '. Not an emergency alert, prediction or safety assessment.'
    if first['n'] is not None:
        head += ' [%s]' % first['n']
    if table:
        def cell(value):
            return str(value or 'Not supplied').replace('|', '\\|').replace('\n', ' ')
        rows = ['| Place | Magnitude | Depth | Review status | Event time (UTC) |',
                '| --- | ---: | ---: | --- | --- |']
        for e in events:
            mag = ('M' + e['magnitude']) if e['magnitude'] else 'Not supplied'
            depth = (e['depth'] + ' km') if e['depth'] else 'Not supplied'
            vals = [e['title'], mag, depth, e['status'] or 'Not supplied', readable(e['time']) or 'Not supplied']
            cite = ' [%s]' % e['n'] if e['n'] is not None else ''
            rows.append('| ' + ' | '.join(cell(v) for v in vals) + ' |' + cite)
        return head + '\n\n' + '\n'.join(rows)
    return head + '\n\n' + '\n'.join(line(e) for e in events)


def synthesize(evidence, question=''):
    """(answer, 'ok') for a USGS feed answer, or (None, None) when it does not apply."""
    events = parse(evidence)
    if not events:
        return None, None
    answer = render(events, table=bool(re.search(r'\btable\b', question or '', re.I)))
    if not answer:
        return None, None
    return answer, 'ok'
