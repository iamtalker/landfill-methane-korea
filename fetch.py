"""Carbon Mapper에서 국내 매립지 다섯 곳의 장면과 메탄 플룸을 받아 data/scenes.csv를 만든다. 가입은 필요 없다."""
import csv
import json
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

API = 'https://api.carbonmapper.org/api/v1/'
SITES = {  # 매립지에서 잡힌 플룸들의 가운데 (경도, 위도)
    '수도권매립지': (126.6010, 37.5760),
    '광주 광역위생매립장': (126.8935, 35.0850),
    '부산 생곡매립장': (128.8730, 35.1252),
    '대구 위생매립장': (128.5145, 35.8745),
    '속초 매립지': (128.5869, 38.1768),
}
NEAR = 0.015  # 이 각도(약 1.5 km) 안의 플룸을 그 매립지의 것으로 본다
FIELDS = ['매립지', '날짜', '장면', '위성', '영역안', '구름', '감도', '감지50', '감지90', '플룸수', '배출량', '불확도']


def get(path):
    with urllib.request.urlopen(API + path, timeout=60) as r:
        return json.load(r)


def inside(point, geometry):
    """점이 실제 촬영 영역 안에 있는지. 네모 범위만 보면 영역 밖인 장면이 섞인다."""
    x, y = point
    polygons = [geometry['coordinates']] if geometry['type'] == 'Polygon' else geometry['coordinates']
    hit = False
    for ring in (r for p in polygons for r in p):
        for (x1, y1), (x2, y2) in zip(ring, ring[1:]):
            if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
                hit = not hit
    return hit


def site_rows(item):
    name, (x, y) = item
    box = [x - NEAR, y - NEAR, x + NEAR, y + NEAR]
    scenes = get('stac/search?collections=l2b-ch4&limit=100&bbox=' + ','.join(map(str, box)))
    plumes = get('catalog/plumes/annotated?limit=100&' + '&'.join(f'bbox={v}' for v in box))
    if scenes['numberMatched'] > len(scenes['features']) or plumes['bbox_count'] > len(plumes['items']):
        raise SystemExit(name + ': 한 번에 다 받지 못했습니다')
    rows = []
    for f in scenes['features']:
        q = f['properties']
        mine = [p for p in plumes['items'] if p['plume_id'].rsplit('-', 1)[0] == f['id']
                and p['gas'] == 'CH4' and p['sector'] == '6A']
        rates = [p['emission_auto'] for p in mine]
        known = bool(rates) and None not in rates
        pod = q.get('cm:pod') or {}
        rows.append({
            '매립지': name, '날짜': q['datetime'][:10], '장면': f['id'],
            '위성': 'EMIT' if f['id'].startswith('emi') else 'Tanager',
            '영역안': int(inside((x, y), f['geometry'])),
            '구름': q['cm:scene:cloud_cover_pct_assessed'],
            '감도': (q.get('cm:sensitivity_mode') or '').replace('_sensitivity', ''),
            '감지50': round(pod['0.5']) if pod else '', '감지90': round(pod['0.9']) if pod else '',
            '플룸수': len(mine),
            '배출량': round(sum(rates), 1) if known else '',
            '불확도': round(sum(p['emission_uncertainty_auto'] ** 2 for p in mine) ** .5, 1) if known else '',
        })
    return sorted(rows, key=lambda r: r['날짜'])


if __name__ == '__main__':
    with ThreadPoolExecutor(3) as pool:
        rows = [r for part in pool.map(site_rows, SITES.items()) for r in part]
    path = Path(__file__).parent / 'data/scenes.csv'
    path.parent.mkdir(exist_ok=True)
    with open(path, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, FIELDS)
        w.writeheader()
        w.writerows(rows)
    print(len(rows), '줄')
