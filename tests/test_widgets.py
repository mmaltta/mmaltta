import sys
import unittest
from datetime import date, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from xml.etree import ElementTree

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import codeforces as cf
import widgets as w


class Widgets(unittest.TestCase):
    def test_dense_chart(self):
        values = [1400 + i % 120 for i in range(2000)]
        values[613], values[1415] = 2200, 610
        kept = w.chart_indices(values)
        self.assertLessEqual(len(kept), 226)
        self.assertTrue({0, 613, 1415, 1999}.issubset(kept))
        self.assertEqual(kept, sorted(set(kept)))
        for n in [1, 4, 13, 100, 500, 2000]:
            history = [dict(newRating=v, oldRating=v+10) for v in values[:n]]
            user = dict(rank='specialist', rating=values[n-1], maxRating=max(values[:n]))
            svg = w.rating(user, history)
            ElementTree.fromstring(svg)
            ticks = [t for t in ElementTree.fromstring(svg).findall('{*}text') if t.get('x') == '50']
            ys = sorted(float(t.get('y')) for t in ticks)
            self.assertTrue(all(b - a >= 10.49 for a, b in zip(ys, ys[1:])))
            self.assertEqual(svg.count('<text '), 7 + len(ticks))
            self.assertNotIn(w.HANDLE, svg)
            if n > 12:
                self.assertIn(svg.count('<circle '), (1, 2))

    def test_only_rated_history_drives_counter(self):
        profile = dict(rating=1614, rank='expert', maxRating=1614, avatar='unused')
        scores = [622, 998, 1332, 1614, 1614]
        rows = [dict(contestId=i, oldRating=old, newRating=new, ratingUpdateTimeSeconds=i)
                for i, (old, new) in enumerate(zip([0] + scores, scores), 1)]
        with TemporaryDirectory() as tmp, patch.object(cf, 'ASSETS', Path(tmp)), \
                patch.object(cf, 'portrait', return_value=''):
            for n in [4, 5]:
                with patch.object(cf, 'api', side_effect=[[profile], rows[:n][::-1]]) as api:
                    cf.update_rating()
                    self.assertEqual([c.args[0] for c in api.call_args_list], ['user.info', 'user.rating'])
                root = ElementTree.parse(Path(tmp) / 'rating.svg').getroot()
                labels = [e.text for e in root.findall('{*}text')]
                self.assertEqual(labels[1:3], ['Contests', str(n)])
                self.assertIn('+282' if n == 4 else '+0', labels)

    def test_layout_with_long_names_and_counts(self):
        for name, score, n in [('newbie', 622, 1), ('candidate master', 1936, 12),
                               ('international grandmaster', 2713, 124),
                               ('legendary grandmaster', 3010, 2000)]:
            user = dict(rank=name, rating=score, maxRating=score)
            rows = [dict(oldRating=score+5, newRating=score)] * n
            root = ElementTree.fromstring(w.rating(user, rows))
            labels = root.findall('{*}text')
            self.assertEqual(labels[2].text, str(n))
            self.assertEqual(labels[4].text, name.title())
            self.assertEqual(labels[2].get('x'), labels[6].get('x'))
            self.assertEqual(labels[4].get('y'), labels[5].get('y'))
            self.assertEqual(root.get('height'), ElementTree.fromstring(w.solved(n)).get('height'))
            if n > 1:
                self.assertLess(float(root.find('{*}polyline').get('stroke-width')), 2)

    def test_rating_bands(self):
        def render(values):
            user = dict(rank='expert', rating=values[-1], maxRating=max(values))
            return ElementTree.fromstring(w.rating(user, [
                dict(newRating=v, oldRating=0 if not i else values[i-1])
                for i, v in enumerate(values)
            ]))

        def bands(root):
            return [(r.get('fill'), r.get('height')) for r in root.findall('.//{*}rect')
                    if r.get('x') == '58' and r.get('fill')]

        for peak, count in [(1614, 5), (1900, 6), (2100, 7), (2300, 8),
                            (2400, 9), (2600, 10), (3000, 10), (3700, 10)]:
            with self.subTest(peak=peak):
                values = [622, 998, 1332, peak]
                initial = bands(render(values))
                self.assertEqual([c for c, _ in initial], [c for _, c in w.BANDS[:count]])
                self.assertEqual(sorted(initial, key=lambda b: -float(b[1])), initial)
                dropped = render(values + [1601])
                self.assertEqual(initial, bands(dropped))
                curve = dropped.find('{*}polyline').get('points').split()
                self.assertLess(float(curve[-2].split(',')[1]), float(curve[-1].split(',')[1]))
                peak_marker = dropped.find('{*}circle[@stroke="#ff4c59"]')
                self.assertEqual(peak_marker.get('cy'), curve[-2].split(',')[1])

    def test_count_fallback(self):
        def row(time, index, verdict='OK'):
            return dict(creationTimeSeconds=time, problem=dict(contestId=42, index=index), verdict=verdict)

        before, after = 1700000000, 1800000000
        data = [row(before, 'A'), row(after, 'A'), row(after, 'B'),
                row(after, 'B'), row(after, 'C', 'WRONG_ANSWER')]
        cf.submission_stats.cache_clear()
        self.addCleanup(cf.submission_stats.cache_clear)
        with TemporaryDirectory() as tmp, patch.object(cf, 'ASSETS', Path(tmp)), \
                patch.object(cf, 'api', return_value=data) as api, \
                patch.object(cf, 'total_solved', side_effect=[OSError(), 111, OSError()]):
            cf.save('solved', w.solved(105))
            self.assertIn('106 problems solved', cf.solved_card())
            cf.update_solved()
            self.assertIn('111 problems solved', cf.solved_card())
            self.assertEqual(api.call_count, 1)

    def test_stats(self):
        parser = cf.ProfileStats()
        parser.feed('<div>105 problems</div><div>solved for all time</div>23 problems solved for the last month')
        self.assertEqual(parser.total(), 105)
        with self.assertRaises(ValueError):
            cf.ProfileStats().total()
        for n in (0, 99, 100, 105, 1321):
            ElementTree.fromstring(w.solved(n))
            self.assertIn(f'Next · {(n//100 + 1)*100}', w.solved(n))

    def test_progress_resets_every_hundred(self):
        for count in (0, 1, 99, 100, 105, 199, 200, 201, 250, 299, 300, 1000, 9999):
            with self.subTest(count=count):
                root = ElementTree.fromstring(w.solved(count))
                ticks = [p for p in root.findall('{*}path') if p.get('stroke-width') == '1.85']
                self.assertEqual(len(ticks), 100)
                self.assertEqual(sum(p.get('stroke') == w.GREEN for p in ticks), count % 100)
                labels = [el.text for el in root.findall('{*}text')]
                self.assertIn(str(count), labels)
                self.assertIn(f'Next · {(count // 100 + 1) * 100}', labels)

    def test_dates(self):
        today = date(2026, 12, 23)
        time = int(datetime(2026, 12, 23, 2, tzinfo=cf.ZoneInfo('UTC')).timestamp())
        row = dict(creationTimeSeconds=time)
        with patch.object(cf, 'api', side_effect=[[row]*1000, [row]]) as api:
            cf.submission_stats.cache_clear()
            active = cf.submission_stats()[0]
            cf.submission_stats.cache_clear()
            self.assertEqual(api.call_count, 2)
        self.assertEqual(len(active), 18)
        self.assertNotIn(today, active)
        self.assertIn('18 days in a row', w.activity(active, today))
        self.assertIn('No current streak', w.activity(active, date(2026, 12, 24)))

    def test_badge_follows_rating_palette(self):
        for score in (622, 1200, 1400, 1614, 1900, 2100, 2400, 3000):
            color = w.colors(score)[0]
            root = ElementTree.fromstring(w.badge(score, '<image width="31" height="31"/>'))
            label, number = root.findall('{*}text')
            self.assertEqual((label.text, number.text), (w.HANDLE, str(score)))
            self.assertEqual(number.get('fill'), color)
            self.assertEqual(root.find('{*}circle').get('stroke'), color)
            self.assertIsNotNone(root.find(f'{{*}}g[@fill="{color}"]'))
            self.assertEqual(root.find('{*}rect').get('fill'), 'url(#badge-bg)')
            self.assertIsNotNone(root.find('.//{*}image'))

    def test_refresh(self):
        user = dict(rating=1930, rank='candidate master', maxRating=1930)
        history = [dict(newRating=1930, oldRating=1614, ratingUpdateTimeSeconds=100)]
        with TemporaryDirectory() as tmp, patch.object(cf,'ASSETS',Path(tmp)), patch.object(cf,'api',side_effect=[[user],history]):
            cf.save('badge',w.badge(1614, '<image x="1"/>'))
            cf.update_rating()
            for name in ['rating','badge']:
                content = (Path(tmp)/(name+'.svg')).read_text()
                ElementTree.fromstring(content)
                self.assertIn('1930',content)
                self.assertNotIn('1614',content)
