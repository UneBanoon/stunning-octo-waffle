#!/usr/bin/env python3
"""Refresh data/emergency-osm.json, the site's copy of OpenStreetMap's emergency services.

It covers British Columbia to Manitoba with a margin. The site reads this copy, not the live search servers, because
those are often too busy to answer. Data (c) OpenStreetMap contributors, ODbL 1.0.

    python3 scripts/update_emergency_osm.py
"""
import json
import pathlib
import re
import sys
import time
import urllib.request

SERVERS = ['https://ovp.dresel.systems/api-na/interpreter', 'https://maps.vk.com/osm/tools/overpass/api/interpreter',
           'https://overpass.private.coffee/api/interpreter']
OUT = pathlib.Path(__file__).resolve().parent.parent / 'data' / 'emergency-osm.json'
# South, west, north, east. One kind is searched at a time, because the servers stop long searches.
AREA = '48,-139.5,60.8,-87'
TAGS = [('police', 'amenity', 'police'), ('fire', 'amenity', 'fire_station'), ('ambulance', 'emergency', 'ambulance_station'), ('hospital', 'amenity', 'hospital')]
# Fewer than this per kind means that a search came back incomplete.
LEAST = {'police': 300, 'fire': 800, 'ambulance': 100, 'hospital': 200}


def search(key, value):
    query = f'[out:json][timeout:80][bbox:{AREA}];nwr["{key}"="{value}"];out center tags;'
    for attempt in range(6):
        for url in SERVERS:
            try:
                req = urllib.request.Request(url, query.encode(), {'Content-Type': 'text/plain', 'User-Agent': 'FieldScreen data refresh'})
                with urllib.request.urlopen(req, timeout=100) as res:
                    data = json.load(res)
                if 'error' in data.get('remark', ''):
                    raise ValueError(data['remark'])
                return data['elements'], data['osm3s']['timestamp_osm_base']
            except Exception as err:  # any failure moves on to the next server
                print(f'  {url}: {err}', file=sys.stderr)
        time.sleep(15 * (attempt + 1))
    sys.exit('No server answered. The file was not changed.')


def clean(*parts):
    return ', '.join(p for p in (re.sub(r'[\s\u200b]+', ' ', p or '').strip() for p in parts) if p)


def main():
    rows, oldest = {}, None
    for kind, key, value in TAGS:
        elements, stamp = search(key, value)
        oldest = min(oldest or stamp, stamp)
        for el in elements:
            t, at = el.get('tags', {}), el.get('center', el)
            if 'lat' not in at or re.search(r'communit\w+ polic', t.get('name', ''), re.I):
                continue
            er = {'yes': 1, 'no': 0}.get(t.get('emergency')) if kind == 'hospital' else None
            street = clean(f"{t.get('addr:housenumber', '')} {t.get('addr:street', '')}")
            rows[kind, el['type'], el['id']] = [kind, clean(t.get('name') or t.get('name:en') or t.get('operator')), clean(street, t.get('addr:city')),
                                                clean(t.get('phone') or t.get('contact:phone')), er, round(at['lat'], 5), round(at['lon'], 5)]
        print(f'{kind}: {len(elements)}', flush=True)
        time.sleep(2)
    counts = {k: sum(r[0] == k for r in rows.values()) for k, _, _ in TAGS}
    print(counts)
    if any(counts[k] < n for k, n in LEAST.items()):
        sys.exit('Too few places came back. The file was not changed.')
    body = ',\n'.join(json.dumps(rows[k], ensure_ascii=False, separators=(',', ':')) for k in sorted(rows))
    OUT.write_text(f'{{"fileDate":"{oldest[:10]}","source":"OpenStreetMap contributors, ODbL 1.0","columns":["kind","name","place","phone","er","lat","lon"],"rows":[\n{body}\n]}}\n', encoding='utf-8')


if __name__ == '__main__':
    main()
