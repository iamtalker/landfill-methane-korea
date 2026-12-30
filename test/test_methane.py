import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
import analyze
import fetch

README = (ROOT / 'README.md').read_text(encoding='utf-8')
PAGE = (ROOT / 'index.html').read_text(encoding='utf-8')


class Methane(unittest.TestCase):
    def setUp(self):
        self.rows = analyze.load()
        self.s = analyze.summarize(self.rows)

    def test_summary_is_current(self):
        saved = json.loads((ROOT / 'data/summary.json').read_text(encoding='utf-8'))
        self.assertEqual(saved, json.loads(json.dumps(self.s)))

    def test_readme_table(self):
        for name, v in self.s['매립지'].items():
            cells = [c.strip().replace(',', '') for c in re.search(rf'\| {name} \|(.+)\|', README).group(1).split('|')]
            want = [v[k] for k in ('맑은 날', '맑은 날 잡힘', '양을 잰 날', '평균')]
            self.assertEqual([int(c) for c in cells[:4]], want, name)
            if v['양을 잰 날'] > 1:
                self.assertEqual(cells[4], f"{v['최소']}~{v['최대']}")

    def test_numbers_in_text(self):
        g, c = self.s['매립지'][analyze.GWANGJU], self.s['매립지'][analyze.CAPITAL]
        early = f"광주 평균이 {g['8월까지 평균']}, 수도권이 {c['8월까지 평균']}"
        late = f"광주 {g['그 뒤 평균']}, 수도권 {c['그 뒤 평균']:,}"
        ratio = f"약 {self.s['매립량당 광주/수도권 평균']:.0f}배"
        for text in (README, PAGE):
            for part in (early, late, ratio):
                self.assertIn(part, text)
        self.assertIn(f"{self.s['세 번씩 찍으면 광주가 더 크게 나올 비율']:.0%}", README)
        self.assertIn(f"{self.s['섞어도 이만큼 차이 날 비율']:.0%}", README)
        self.assertGreaterEqual(self.s['매립량당 광주 최소/수도권 최대'], 8)

    def test_matches_carbon_mapper_sources(self):
        """2026-12-30에 Carbon Mapper가 공개한 배출원 값 = 잡힌 날 평균 × 잡힌 비율."""
        published = {analyze.GWANGJU: (598.68, 11, 14), analyze.CAPITAL: (670.88, 8, 11),
                     '부산 생곡매립장': (490.95, 4, 8), '대구 위생매립장': (447.51, 3, 9)}
        for name, (rate, hit, seen) in published.items():
            v = [r['배출량'] for r in analyze.usable(self.rows, name) if r['배출량']]
            self.assertAlmostEqual(sum(v) / len(v) * hit / seen, rate, delta=0.5, msg=name)

    def test_scene_outside_footprint_is_dropped(self):
        self.assertNotIn('2025-06-01', [r['날짜'] for r in analyze.usable(self.rows, analyze.CAPITAL)])

    def test_unknown_amount_is_not_zero(self):
        unknown = [r for r in self.rows if r['플룸수'] and r['배출량'] is None]
        self.assertEqual(len(unknown), 7)

    def test_inside(self):
        square = {'type': 'Polygon', 'coordinates': [[[0, 0], [2, 0], [2, 2], [0, 2], [0, 0]]]}
        self.assertTrue(fetch.inside((1, 1), square))
        self.assertFalse(fetch.inside((3, 1), square))


if __name__ == '__main__':
    unittest.main()
