from calendar import month_abbr
from datetime import timedelta
from html import escape
from math import cos, sin, tau

HANDLE = 'mmaltta'
WHITE, MUTED, GRID = '#f0f5fc', '#a5b6cc', '#27354a'
GREEN = '#56df9e'
FONT = 'Arial, Helvetica, sans-serif'


def colors(rating):
    return next((light, solid) for ceiling, light, solid in [
        (1200, '#b6c3d2', '#606b79'), (1400, '#56df9e', '#008036'),
        (1600, '#4eddd7', '#007f82'), (1900, '#76adff', '#3431ff'),
        (2100, '#d49aff', '#9518bf'), (2400, '#ffc16c', '#ac5400'),
        (float('inf'), '#ff7987', '#d01427')
    ] if rating < ceiling)


def text(x, y, value, size=15, color=WHITE, weight=400, anchor='start'):
    return (f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" '
            f'font-weight="{weight}" text-anchor="{anchor}">{escape(str(value))}</text>')


def svg(name, w, h, title, body, panel=True):
    base = f"""<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="{w}" height="{h}" viewBox="0 0 {w} {h}" font-family="{FONT}">
<title>{escape(title)}</title>"""
    if panel:
        base += f"""
<defs><linearGradient id="{name}-bg" x2="0.85" y2="1">
<stop stop-color="#111d30"/><stop offset="1" stop-color="#0c1422"/>
</linearGradient></defs>
<rect x=".5" y=".5" width="{w-1}" height="{h-1}" rx="14" fill="url(#{name}-bg)" stroke="#26354b"/>"""
    return '\n'.join([base, *body, '</svg>', ''])


def badge(score, avatar):
    color = colors(score)[0]
    body = [
        f'''<defs><clipPath id="portrait"><circle cx="22" cy="22" r="15"/></clipPath></defs>
<circle cx="22" cy="22" r="16" fill="#0c1422" stroke="{color}" stroke-opacity=".65" stroke-width="1.2"/>
<g clip-path="url(#portrait)">{avatar}</g>
<g fill="{color}">
<path d="M47 17l4 3.6 3.2-5.5 3.2 5.5 4-3.6-2.2 8.1H49.2Z" stroke="{color}" stroke-width=".8" stroke-linejoin="round"/>
<rect x="49.3" y="27" width="9.8" height="1.8" rx=".9"/>
</g>
<path d="M142 12v20" stroke="#34445a"/>''',
        text(68, 27.5, HANDLE, 16, WHITE, 700),
        text(177, 28.5, score, 18, color, 700, 'middle')]
    return svg('badge', 212, 44, f'{HANDLE} · Codeforces {score}', body)


def chart_indices(values, bins=112):
    if len(values) <= bins * 2:
        return list(range(len(values)))
    indices = {0, len(values) - 1}
    for b in range(bins):
        bucket = range(b * len(values) // bins, (b + 1) * len(values) // bins)
        indices.add(min(bucket, key=values.__getitem__))
        indices.add(max(bucket, key=values.__getitem__))
    return sorted(indices)


# Lower rating bound and the background colour of each Codeforces rank.
BANDS = (
    (None, '#364254'), (1200, '#17653e'), (1400, '#107578'),
    (1600, '#314d9d'), (1900, '#853e9b'), (2100, '#a85e2f'),
    (2300, '#b56b1b'), (2400, '#a24250'), (2600, '#992434'),
    (3000, '#68182d'),
)


CARD_HEIGHT = 216
MARGIN = 22
RIGHT = 494 - MARGIN


def rating_header(score, rank, peak, delta, contests):
    color = colors(score)[0]
    change = GREEN if delta > 0 else '#ff7987' if delta < 0 else MUTED
    digits = len(str(contests))
    count_x = RIGHT - 9 * digits
    medal_x = count_x - 86
    divider = RIGHT - 26 - 8 * len(str(abs(delta)))
    rank_x = MARGIN + round(17.8 * len(str(score))) + 11
    return [
        '''<g transform="translate(22 19)"><rect y="6" width="5" height="11" rx="1" fill="#ffca45"/>
<rect x="7" width="5" height="17" rx="1" fill="#449dff"/>
<rect x="14" y="4" width="5" height="13" rx="1" fill="#ff616b"/></g>''',
        text(51, 34, 'Rating history', 17, WHITE, 700),
        f'''<g transform="translate({medal_x} 19)" stroke="#dae4f2" stroke-width="1.65" stroke-linejoin="round" fill="none">
<path d="M4.5 10.8L2.6 17 8 14.6 13.4 17 11.5 10.8"/>
<path d="M13.8 6.5a5.8 5.8 0 1 1-11.6 0 5.8 5.8 0 1 1 11.6 0Z"/></g>''',
        text(medal_x + 22, 33, 'Contests', 14, '#d3deec', 400),
        text(RIGHT, 33, contests, 15, WHITE, 700, 'end'),
        text(MARGIN-1, 75, score, 32, color, 700),
        text(rank_x, 70, rank, 16 if len(rank) < 21 else 14, color, 700),
        text(divider - 16, 70, f'Peak {peak}', 14, MUTED, 400, 'end'),
        f'<path d="M{divider} 57v15" stroke="#34445a"/>',
        text(RIGHT, 70, f'{delta:+}', 15, change, 700, 'end')
    ]


def rating(user, history):
    values = [int(c['newRating']) for c in history]
    if not values or values[-1] != int(user['rating']):
        raise ValueError('Waiting for Codeforces profile and rating history to agree')
    n = len(values)
    score, peak = values[-1], max(max(values), int(user['maxRating']))
    rank = user['rank'].title()
    delta = score - int(history[-1]['oldRating'])
    body = rating_header(score, rank, peak, delta, n)

    # Keep the next rank visible above the highest rating, even after a drop.
    next_rank = next((r for r, _ in BANDS[1:] if r > peak), None)
    high = max(peak + 180, (next_rank or peak) + 100)
    low = min(1050, min(values) - 150)
    left, top, width, height = 58, 92, RIGHT - 58, CARD_HEIGHT - 92 - MARGIN

    def y(value):
        return round(top + height * (high - value) / (high - low), 2)

    body.append(f'<defs><clipPath id="rank-area"><rect x="{left}" y="{top}" width="{width}" height="{height}" rx="6"/></clipPath></defs>')
    body.append('<g clip-path="url(#rank-area)">')
    boundaries = []
    for start, fill in BANDS:
        if start is not None and start >= high:
            break
        edge = top + height if start is None else y(start)
        body.append(f'<rect x="{left}" y="{top}" width="{width}" height="{round(edge-top,2)}" fill="{fill}"/>')
        if start is not None:
            boundaries.append(start)
    for r in boundaries:
        body.append(f'<path d="M{left} {y(r)}h{width}" stroke="white" opacity=".13" stroke-width=".7"/>')
    body.append('</g>')

    # On compressed charts, skip neighbouring tick labels, never the bands.
    labels = []
    for r in [1600, 1900, 1200, 2400, 3000, next_rank, 1400, 2100, 2600, 2300]:
        if r in boundaries and all(abs(y(r) - y(k)) >= 11.5 for k in labels):
            labels.append(r)
    for r in sorted(labels):
        body.append(text(50, round(y(r)+3.6, 2), r, 11, MUTED, 400, 'end'))

    indices = chart_indices(values)
    points = [(round(left + 6 + (width-12) * (i/(n-1) if n > 1 else 1), 2),
               y(values[i])) for i in indices]
    line = ' '.join(f'{x},{py}' for x, py in points)
    gold = '#ffda68'
    if n > 1:
        weight = 1.95 if n <= 24 else 1.65 if n <= 80 else 1.4
        body.append(f'<polyline points="{line}" fill="none" stroke="{gold}" stroke-width="{weight}" stroke-linecap="round" stroke-linejoin="round"/>')
    peak_i = max(indices, key=lambda i: (values[i], i))
    for i, (x, py) in zip(indices, points):
        if i == peak_i:
            body.append(f'<circle cx="{x}" cy="{py}" r="3.65" fill="white" stroke="#ff4c59" stroke-width="1.9"/>')
        elif i == n - 1 or n <= 12:
            body.append(f'<circle cx="{x}" cy="{py}" r="3" fill="white" stroke="{gold}" stroke-width="1.6"/>')
    return svg('rating', 494, CARD_HEIGHT, f'{n} rated contests · {rank} · {score} · Peak {peak} · Last change {delta:+}', body)


def solved(count):
    progress = count % 100
    target = count - progress + 100
    body = [f'<path d="M22 27a8 8 0 1 0 16 0a8 8 0 1 0-16 0M26 27l3 3 5-6" stroke="{GREEN}" stroke-width="1.9" fill="none" stroke-linecap="round" stroke-linejoin="round"/>',
            text(48, 34, 'Problems solved', 17, WHITE, 700)]
    for i in range(100):
        theta = tau * (.37 + .76 * i / 99)
        color = GREEN if i < progress else '#304159'
        def coord(r):
            return f'{129.2 + r * cos(theta):.2f},{130 + r * sin(theta):.2f}'
        body.append(f'<path d="M{coord(63)}L{coord(72)}" stroke="{color}" stroke-width="1.85" stroke-linecap="round"/>')
    body += [text(129.2, 142, count, 36 if count < 1000 else 30, WHITE, 700, 'middle'),
             text(129.2, 189, f'Next · {target}', 14, MUTED, 400, 'middle')]
    return svg('solved', 258.4, CARD_HEIGHT, f'{count} problems solved · {progress}% of this hundred · Next milestone {target}', body)


def activity(days, today):
    first = today - timedelta(days=364 + (today.weekday() + 1) % 7)
    active = {d for d in days if first <= d <= today}
    streak = 0
    end = today if today in active else today - timedelta(days=1)
    while end - timedelta(days=streak) in days:
        streak += 1
    body = [f"""<g transform="translate(22 18)" fill="none" stroke="{GREEN}" stroke-width="1.7" stroke-linecap="round">
<rect x="1" y="3" width="16" height="15" rx="3"/><path d="M5 1v4m8-4v4M1 8h16"/></g>""",
        text(51, 33, 'Codeforces activity', 17, WHITE, 700),
        text(738, 33, f'{streak} day{"s" if streak != 1 else ""} in a row' if streak else 'No current streak', 15, GREEN if streak else MUTED, 700, 'end')]
    for i, day in [(1,'Mon'),(3,'Wed'),(5,'Fri')]:
        body.append(text(21, 79+i*12.85, day, 12, MUTED))
    for col in range(53):
        start = first + timedelta(weeks=col)
        x = round(59 + col * 12.85, 2)
        if start.day <= 7 and col < 52:
            body.append(text(x, 58, month_abbr[start.month], 12, MUTED))
        for row in range(7):
            day = start + timedelta(days=row)
            if day > today:
                break
            fill = '#36cb80' if day in active else '#233146'
            y = round(69 + row * 12.85, 2)
            body.append(f'<rect x="{x}" y="{y}" width="10.6" height="10.6" rx="2" fill="{fill}"/>')
    return svg('activity', 760, 176, f'{len(active)} active days · {streak} day streak', body)
