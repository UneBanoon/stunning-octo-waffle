#!/usr/bin/env python3
"""Copy CER open data files into data/ for the map.

  incidents      comprehensive pipeline incident file  -> data/cer-incidents.json
  contamination  notices of contamination              -> data/cer-contamination.json

The CER server sends no CORS headers, so the map cannot read the CSVs directly. This keeps
every row and every column of each CSV, unchanged apart from surrounding spaces.

Usage: python3 scripts/update_cer_data.py {incidents,contamination} [--check] [local.csv]
  --check    also compare the written file with the CSV, value by value
  local.csv  read this file instead of downloading
"""
import csv
import email.utils
import io
import json
import pathlib
import sys
import urllib.request

DATA = pathlib.Path(__file__).resolve().parent.parent / 'data'
# 'required' lists the columns that index.html reads by name. If the CER renames one, stop and keep the old copy.
SETS = {
    'incidents': {
        'url': 'https://www.cer-rec.gc.ca/open/incident/pipeline-incidents-comprehensive-data.csv',
        'out': DATA / 'cer-incidents.json',
        'id': 'Incident Number',
        'required': [
            'Incident Number', 'Incident Types', 'Reported Date', 'Nearest Populated Centre', 'Province', 'Company', 'Status',
            'Latitude', 'Longitude', 'Approximate Volume Released (m3)', 'Substance', 'Release Type', 'Significant',
            'What happened category', 'Detailed what happened', 'Why it happened category', 'Detailed why it happened',
        ],
    },
    'contamination': {
        'url': 'https://www.cer-rec.gc.ca/open/compliance/contamination.csv',
        'out': DATA / 'cer-contamination.json',
        'id': 'Event ID',
        'required': [
            'Event ID', 'Company Name', 'Pipeline Name', 'Facility Name', 'Province', 'Applicable Land Use', 'Latitude', 'Longitude',
            'Contaminated Site Description', 'Final Submission Date', 'Site Status', 'Contaminants at the Site',
            'Other Contaminants Not Shown In List', 'Initial Estimate of Contaminated Soil (m3)', 'Site Within 30 Meters Of Waterbody',
            'Summary of Actions Taken to Mitigate Contamination', 'Summary of Actions Planned to Mitigate Contamination',
            'Annual Update Year',
        ],
    },
}


def download(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (compatible; FieldScreen data refresh)'})
    with urllib.request.urlopen(req, timeout=120) as res:
        modified = res.headers.get('Last-Modified')
        date = email.utils.parsedate_to_datetime(modified).date().isoformat() if modified else ''
        return res.read(), date


def parse(raw):
    try:
        text = raw.decode('utf-8-sig')
    except UnicodeDecodeError:
        text = raw.decode('cp1252')
    rows = [[c.strip() for c in r] for r in csv.reader(io.StringIO(text, newline='')) if any(c.strip() for c in r)]
    return rows[0], rows[1:]


def validate(spec, columns, rows):
    missing = [c for c in spec['required'] if c not in columns]
    if missing:
        sys.exit(f'Columns missing from the CER file: {missing}')
    if len(set(columns)) != len(columns):
        sys.exit('The CER file has repeated column names')
    bad = [i for i, r in enumerate(rows, 2) if len(r) != len(columns)]
    if bad:
        sys.exit(f'Rows with the wrong number of columns: {bad[:10]}')
    numbers = [r[columns.index(spec['id'])] for r in rows]
    if len(set(numbers)) != len(numbers):
        sys.exit('The CER file has repeated record numbers')
    lat, lon = columns.index('Latitude'), columns.index('Longitude')
    for n, r in zip(numbers, rows):
        try:
            float(r[lat]), float(r[lon])
        except ValueError:
            print(f'Warning: {n} has no usable location and cannot be drawn on the map')
    if spec['out'].exists():
        before = len(json.loads(spec['out'].read_text(encoding='utf-8'))['rows'])
        if len(rows) < before * 0.9:
            sys.exit(f'Only {len(rows)} records, down from {before}. Not replacing the saved copy.')


def main():
    args = [a for a in sys.argv[1:] if a != '--check']
    if not args or args[0] not in SETS:
        sys.exit(f'Say which file to refresh: {" or ".join(SETS)}')
    name, spec = args[0], SETS[args[0]]
    out = spec['out']
    raw, date = (pathlib.Path(args[1]).read_bytes(), '') if len(args) > 1 else download(spec['url'])
    columns, rows = parse(raw)
    validate(spec, columns, rows)
    out.parent.mkdir(exist_ok=True)
    head = json.dumps({'source': spec['url'], 'fileDate': date, 'columns': columns}, ensure_ascii=False, indent=1)
    body = ',\n'.join(json.dumps(r, ensure_ascii=False, separators=(',', ':')) for r in rows)
    out.write_text(f'{head[:-2]},\n "rows": [\n{body}\n]}}\n', encoding='utf-8')
    if '--check' in sys.argv:
        saved = json.loads(out.read_text(encoding='utf-8'))
        if saved['columns'] != columns or saved['rows'] != rows:
            sys.exit('The saved copy does not match the CER file')
        print('Saved copy matches the CER file, value by value')
    print(f'{name}: {len(rows)} records, {len(columns)} columns, CER file dated {date or "unknown"}')


if __name__ == '__main__':
    main()
