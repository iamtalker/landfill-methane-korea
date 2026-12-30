"""data/scenes.csv를 읽어 data/summary.json을 만든다."""
import csv
import json
from itertools import combinations
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).parent
CAPITAL, GWANGJU = '수도권매립지', '광주 광역위생매립장'
# 묻은 양(만 ㎥). 수도권: 수도권매립지관리공사가 공개한 제1, 2, 3-1매립장 부피의 합(2026-08-28).
# 광주: 광주환경공단이 공개한 용량 948만 ㎥(2026-02-20)에 2025년 12월까지의 사용률 49%(신문 기사)를 곱한 값.
VOLUME = {CAPITAL: 16560, GWANGJU: 948 * .49}
REPORT_END = '2025-08-31'


def load():
    with open(ROOT / 'data/scenes.csv', encoding='utf-8-sig', newline='') as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        for k in ('영역안', '구름', '플룸수'):
            r[k] = int(float(r[k]))
        for k in ('감지50', '감지90', '배출량', '불확도'):
            r[k] = float(r[k]) if r[k] else None
    return rows


def usable(rows, site):
    """매립지가 촬영 영역에 든 Tanager 장면. EMIT은 약 1,200 kg/h가 넘어야 절반쯤 잡혀서 뺀다."""
    return [r for r in rows if r['매립지'] == site and r['위성'] == 'Tanager' and r['영역안']]


def chance_reversed(a, b, k=3):
    """두 곳을 k번씩만 찍었을 때 a의 평균이 b보다 크게 나오는 비율. 가능한 조합을 모두 센다."""
    A, B = ([mean(c) for c in combinations(v, k)] for v in (a, b))
    return sum(x > y for x in A for y in B) / (len(A) * len(B))


def permutation_p(a, b):
    """두 곳의 값을 섞어 다시 나눴을 때 평균 차이가 지금만큼 벌어지는 비율."""
    z, gap = a + b, abs(mean(a) - mean(b))
    n = hit = 0
    for pick in combinations(range(len(z)), len(a)):
        x = [z[i] for i in pick]
        y = [z[i] for i in range(len(z)) if i not in pick]
        n += 1
        hit += abs(mean(x) - mean(y)) >= gap - 1e-9
    return hit / n


def summarize(rows):
    sites = {}
    for name in dict.fromkeys(r['매립지'] for r in rows):
        u = usable(rows, name)
        clear = [r for r in u if r['구름'] <= 25]
        q = [r for r in u if r['배출량']]
        early = [r['배출량'] for r in q if r['날짜'] <= REPORT_END]
        late = [r['배출량'] for r in q if r['날짜'] > REPORT_END]
        sites[name] = {
            '찍은 날': len(u), '잡힌 날': sum(r['플룸수'] > 0 for r in u),
            '맑은 날': len(clear), '맑은 날 잡힘': sum(r['플룸수'] > 0 for r in clear),
            '양을 잰 날': len(q), '평균': round(mean(r['배출량'] for r in q)),
            '최소': round(min(r['배출량'] for r in q)), '최대': round(max(r['배출량'] for r in q)),
            '8월까지 평균': round(mean(early)) if early else None, '8월까지 날': len(early),
            '그 뒤 평균': round(mean(late)) if late else None, '그 뒤 날': len(late),
            '값': [[r['날짜'], round(r['배출량']), round(r['불확도'])] for r in q],
        }
    v = {n: [x['배출량'] for x in usable(rows, n) if x['배출량']] for n in (CAPITAL, GWANGJU)}
    return {
        '마지막 장면': max(r['날짜'] for r in rows),
        '매립지': sites,
        '세 번씩 찍으면 광주가 더 크게 나올 비율': round(chance_reversed(v[GWANGJU], v[CAPITAL]), 2),
        '섞어도 이만큼 차이 날 비율': round(permutation_p(v[GWANGJU], v[CAPITAL]), 2),
        '매립량당 광주/수도권 평균': round(mean(v[GWANGJU]) / VOLUME[GWANGJU] / (mean(v[CAPITAL]) / VOLUME[CAPITAL]), 1),
        '매립량당 광주 최소/수도권 최대': round(min(v[GWANGJU]) / VOLUME[GWANGJU] / (max(v[CAPITAL]) / VOLUME[CAPITAL]), 1),
    }


if __name__ == '__main__':
    s = summarize(load())
    (ROOT / 'data/summary.json').write_text(json.dumps(s, ensure_ascii=False, indent=1), encoding='utf-8')
    print(json.dumps(s, ensure_ascii=False, indent=1))
