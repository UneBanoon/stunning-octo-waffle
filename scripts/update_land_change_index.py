#!/usr/bin/env python3
"""Rebuild data/land-change-index.json, the list of AlphaEarth files that the Land change tool reads.

    pip install pyarrow
    python3 scripts/update_land_change_index.py

Google adds a year to the dataset about once a year. This script reads Google's own file list (about 70 MB) and keeps
the files over western Canada. The new year then appears in the tool by itself. No satellite data is copied.
"""
import io
import json
import pathlib
import struct
import urllib.request

import pyarrow.parquet as pq

BASE = 'https://storage.googleapis.com/alphaearth_foundations/'
OUT = pathlib.Path(__file__).resolve().parent.parent / 'data' / 'land-change-index.json'
SIZE, WEST0 = 81920, 8480          # each file is 8192 x 8192 pixels of 10 m; files line up on this UTM grid
ZONES = range(7, 17)               # 141 W to 87 W
LAT, LON = (48, 60.3), (-139.5, -88)


def fetch(path, first=None, last=None):
    headers = {} if first is None else {'Range': f'bytes={first}-{last}'}
    return urllib.request.urlopen(urllib.request.Request(BASE + path, headers=headers), timeout=300).read()


def check_layout(path):
    """The browser code relies on this layout, so stop if Google ever changes it."""
    head = fetch(path, 0, 65535)
    assert head[:4] == b'II+\0', f'{path}: not a little-endian BigTIFF'
    at = struct.unpack('<Q', head[8:16])[0]
    tags = {}
    for i in range(struct.unpack('<Q', head[at:at + 8])[0]):
        tag, kind, count, value = struct.unpack('<HHQQ', head[at + 8 + 20 * i:at + 28 + 20 * i])
        tags[tag] = (kind, count, value)
    got = [tags[t][2] for t in (256, 257, 259, 277, 284, 322, 323)]
    assert got == [8192, 8192, 50000, 64, 2, 1024, 1024], f'{path}: unexpected layout {got}'
    assert tags.get(317, (0, 0, 1))[2] == 1, f'{path}: uses a predictor'
    assert tags[324][:2] == (16, 4096) and tags[325][:2] == (4, 4096), f'{path}: unexpected block tables'
    assert tags[324][2] + 32768 <= 65536 and tags[325][2] + 16384 <= 65536, f'{path}: block tables are past 64 KB'
    at = tags[34264][2]
    m = struct.unpack('<8d', head[at:at + 64])
    assert m[0] == 10 and m[5] == 10, f'{path}: rows do not run south to north at 10 m'


def main():
    cols = ['path', 'year', 'utm_zone', 'utm_west', 'utm_south', 'wgs84_west', 'wgs84_south', 'wgs84_east', 'wgs84_north']
    table = pq.read_table(io.BytesIO(fetch('satellite_embedding/v1/annual/aef_index.parquet')), columns=cols)
    files = {}
    for r in table.to_pylist():
        zone = r['utm_zone']
        if not zone.endswith('N') or int(zone[:-1]) not in ZONES:
            continue
        if r['wgs84_north'] < LAT[0] or r['wgs84_south'] > LAT[1] or r['wgs84_east'] < LON[0] or r['wgs84_west'] > LON[1]:
            continue
        col, row = (r['utm_west'] - WEST0) / SIZE, r['utm_south'] / SIZE
        assert col == int(col) and row == int(row), f'off the grid: {r}'
        files.setdefault(f'{zone[:-1]}_{int(col)}_{int(row)}', {})[r['year']] = r['path'].split('/')[-1].removesuffix('.tiff')
    years = sorted({y for f in files.values() for y in f})
    for year in years:
        for key in (min(files), max(files)):
            if year in files[key]:
                check_layout(f'satellite_embedding/v1/annual/{year}/{key.split("_")[0]}N/{files[key][year]}.tiff')
    out = {'years': years, 'files': {k: [files[k].get(y, '') for y in years] for k in sorted(files)}}
    OUT.write_text(json.dumps(out, separators=(',', ':')) + '\n')
    print(f'{len(files)} map squares, {years[0]} to {years[-1]}, {OUT.stat().st_size // 1024} KB')


if __name__ == '__main__':
    main()
