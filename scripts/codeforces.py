import base64
import json
import re
import time
from datetime import date, datetime, timedelta
from html.parser import HTMLParser
from pathlib import Path
from urllib.error import URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

from widgets import HANDLE, activity, badge, rating, solved

ASSETS = Path(__file__).resolve().parents[1] / 'assets'
ZONE = ZoneInfo('America/Recife')
ERRORS = (URLError, OSError, ValueError, KeyError, IndexError, TimeoutError)


def read(url, limit=12_000_000):
    request = Request(url, headers={'User-Agent': f'GitHub-profile/{HANDLE}'})
    with urlopen(request, timeout=20) as response:
        data = response.read(limit + 1)
    if len(data) > limit:
        raise ValueError('Oversized response')
    return data


def api(method, **params):
    url = 'https://codeforces.com/api/' + method + '?' + urlencode(params)
    for attempt in range(3):
        time.sleep(3 + 4 * attempt)
        try:
            data = json.loads(read(url))
            if data['status'] != 'OK' or not isinstance(data['result'], list):
                raise ValueError('Codeforces API error')
            return data['result']
        except ERRORS:
            if attempt == 2:
                raise


def portrait(url):
    if url.startswith('//'):
        url = 'https:' + url
    host = urlsplit(url).hostname or ''
    if urlsplit(url).scheme != 'https' or not (host == 'codeforces.com' or host.endswith(('.codeforces.com', '.codeforces.org'))):
        raise ValueError('Unexpected avatar host')
    raw = read(url, 500_000)
    for magic, kind in [(b'\xff\xd8\xff', 'jpeg'), (b'\x89PNG', 'png'), (b'GIF8', 'gif')]:
        if raw.startswith(magic):
            data = base64.b64encode(raw).decode('ascii')
            return (f'<image x="6.5" y="6.5" width="31" height="31" preserveAspectRatio="xMidYMid slice" '
                    f'xlink:href="data:image/{kind};base64,{data}"/>')
    raise ValueError('Unsupported avatar type')


class ProfileStats(HTMLParser):
    def __init__(self):
        super().__init__()
        self.words = []

    def handle_data(self, data):
        self.words.append(data)

    def total(self):
        summary = ' '.join(' '.join(self.words).split())
        match = re.search(r'([0-9,]+) problems? solved for all time\b', summary, re.I)
        if not match:
            raise ValueError('Could not verify the all-time total')
        return int(match[1].replace(',', ''))


def total_solved():
    parser = ProfileStats()
    parser.feed(read(f'https://codeforces.com/profile/{HANDLE}?locale=en').decode())
    return parser.total()


def active_dates(today):
    cutoff = today - timedelta(days=370)
    # These dates are visible in the original calendar, including non-public activity.
    days = {date(2026, 12, d) for d in range(5, 23)}
    page_size = 1000
    offset = 1
    while True:
        rows = api('user.status', handle=HANDLE, **{'from': offset, 'count': page_size})
        if not rows and offset == 1:
            raise ValueError('Empty submission history')
        for row in rows:
            day = datetime.fromtimestamp(row['creationTimeSeconds'], ZONE).date()
            if day < cutoff:
                return days
            days.add(day)
        if len(rows) < page_size:
            return days
        offset += page_size


def update_rating():
    user = api('user.info', handles=HANDLE, lang='en')[0]
    history = sorted(api('user.rating', handle=HANDLE), key=lambda c: c['ratingUpdateTimeSeconds'])
    card = rating(user, history)
    try:
        avatar = portrait(user['avatar'])
    except ERRORS:
        print('::warning::Reusing the previous avatar')
        old = (ASSETS / 'badge.svg').read_text(encoding='utf-8')
        avatar = re.search(r'<image [^>]+/>', old)
        avatar = avatar.group() if avatar else ''
    save('badge', badge(user['rating'], avatar))
    save('rating', card)


def save(name, value):
    (ASSETS / f'{name}.svg').write_text(value, encoding='utf-8')


def update_activity():
    today = datetime.now(ZONE).date()
    save('activity', activity(active_dates(today), today))


def update_solved():
    save('solved', solved(total_solved()))


if __name__ == '__main__':
    ASSETS.mkdir(exist_ok=True)
    failed = []
    for update in [update_rating, update_activity, update_solved]:
        try:
            update()
        except ERRORS as error:
            failed.append(update.__name__)
            print(f'::warning::{update.__name__} kept previous data ({type(error).__name__})')
    if failed:
        raise SystemExit('Unavailable: ' + ', '.join(failed))
