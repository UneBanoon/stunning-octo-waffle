#!/usr/bin/env python3
"""Copy the AER's spatial datasets into data/aer/ in small pieces the map can load.

The AER publishes these as ZIP files at
https://www.aer.ca/data-and-performance-reports/activity-and-data/spatial-data and sends no CORS
headers, so the map cannot read them directly. This keeps every mapped record, with the columns
that matter on a map, under readable names.

Output:
  data/aer/index.json          per layer: AER file date, column names, record count and file list
  data/aer/<layer>/all.json    small layers, in one file
  data/aer/<layer>/<x>_<y>.json  large layers, one file per 0.5 degree x 0.25 degree cell

Each file is a list of records: [id, geometry, value, value, ...]. The id is a checksum
of the record, so an unchanged record keeps its id and its place in the file. Coordinates are integers in
1/100000 degree. A point is [x, y]. A line is a list of paths and a polygon is a list of rings,
each [x, y, dx, dy, dx, dy, ...]. A record that crosses cells is in each of them, with the same id.

Needs: pip install geopandas pyogrio shapely
Usage: python3 scripts/update_aer_data.py [--only layer,layer] [--cache folder]
  --only   rebuild just these layers
  --cache  keep the downloaded ZIP files here and reuse them
"""
import argparse
import datetime
import email.utils
import json
import pathlib
import shutil
import tempfile
import urllib.request
import zipfile
import zlib

import geopandas as gpd
import numpy as np
import pandas as pd
import pyogrio
import shapely

BASE = 'https://static.aer.ca/prd/'
OUT = pathlib.Path(__file__).resolve().parent.parent / 'data' / 'aer'
CELL_X, CELL_Y = 0.5, 0.25
SCALE = 100000

ZIPS = {
    'pipelines': 'data/pipeline/Pipelines_SHP.zip',
    'installations': 'data/pipeline/Pipeline_Installations_SHP.zip',
    'wells': 'documents/sts/st37/ST_37_GeoDB.zip',
    'abandoned': 'data/wells/ABNDWells_SHP.zip',
    'revised': 'data/wells/Revised_Abandoned_Well_Locations_Shapefile.zip',
    'facilities': 'data/codes/ST102-SHP.zip',
    'incidents': 'documents/data/FIS_EDD_SHP.zip',
    'coal': 'data/shapefiles/Coal_Mines_Alberta_SHP.zip',
    'rtf': 'data/wells/PLA_RTF_SHP.zip',
    'schemes': 'data/shapefiles/Scheme_Approval_SHP.zip',
    'orders': 'data/shapefiles/AER_Order_System_SHP.zip',
    'areas': 'data/shapefiles/AER_Operational_Areas_SHP.zip',
}


class Source:
    """Downloads each ZIP once and remembers its date."""

    def __init__(self, work, cache):
        self.work, self.cache, self.done = work, cache, {}

    def folder(self, key):
        if key in self.done:
            return self.done[key][0]
        name = ZIPS[key].rsplit('/', 1)[1]
        path = (self.cache or self.work) / name
        stamp = path.with_suffix('.date')
        if not (path.exists() and stamp.exists()):
            print(f'downloading {name}')
            req = urllib.request.Request(BASE + ZIPS[key], headers={'User-Agent': 'Mozilla/5.0 (compatible; FieldScreen data refresh)'})
            with urllib.request.urlopen(req, timeout=300) as res, open(path, 'wb') as f:
                shutil.copyfileobj(res, f)
                modified = res.headers.get('Last-Modified')
            stamp.write_text(email.utils.parsedate_to_datetime(modified).date().isoformat() if modified else '')
        folder = self.work / key
        with zipfile.ZipFile(path) as z:
            z.extractall(folder)
        self.done[key] = (folder, stamp.read_text())
        return folder

    def date(self, key):
        self.folder(key)
        return self.done[key][1]

    def read(self, key, pattern, layer=None):
        """The one file that matches, in latitude/longitude. Fails if the AER renames it."""
        hits = [p for p in self.folder(key).rglob(pattern) if '10TM' not in p.name and '10_TM' not in p.name]
        if len(hits) != 1:
            raise SystemExit(f'{key}: expected one {pattern}, found {len(hits)}')
        return pyogrio.read_dataframe(hits[0], layer=layer).to_crs(4269)


def blank(v):
    return v is None or v is pd.NaT or (isinstance(v, float) and np.isnan(v)) or str(v).strip().lower() in ('', 'none', 'nan', '<null>', 'nat')


def text(v):
    if blank(v):
        return ''
    if isinstance(v, (pd.Timestamp, datetime.date)):
        return v.strftime('%Y-%m-%d')
    if isinstance(v, (float, np.floating)):
        return f'{round(float(v), 4):g}' if abs(v) < 1e5 else f'{v:.1f}'
    return ' '.join(str(v).split())


def ymd(v):
    """20190827150015 or 05/28/1949 -> 2019-08-27 or 1949-05-28."""
    s = text(v)
    if len(s) >= 8 and s[:8].isdigit():
        return f'{s[:4]}-{s[4:6]}-{s[6:8]}'
    if len(s) == 10 and s[2] == s[5] == '/':
        return f'{s[6:]}-{s[:2]}-{s[3:5]}'
    return s


def table(df, columns, **made):
    """Readable columns: columns maps new name -> source column (or a (column, function) pair)."""
    out = {}
    for name, src in columns.items():
        col, fn = src if isinstance(src, tuple) else (src, text)
        out[name] = [fn(v) for v in df[col]]      # KeyError if the AER renames a column
    out.update(made)
    return gpd.GeoDataFrame(out, geometry=df.geometry.values, crs=4269)


def with_unit(unit):
    return lambda v: '' if blank(v) or float(v) == 0 else f'{text(v)} {unit}'.strip()


# ── Layers ────────────────────────────────────────────────────────────────────
def pipelines(s):
    d = s.read('pipelines', 'Pipelines_*.shp')
    return table(d, {
        'Licence and line': 'LIC_LI_NO', 'Company': 'COMP_NAME', 'Status': 'SEG_STATUS', 'Substance': 'SUBSTANCE1', 'Second substance': 'SUBSTANCE2',
        'Outside diameter': ('OUT_DIAMET', with_unit('mm')), 'Wall thickness': ('WALL_THICK', with_unit('mm')), 'Material': 'PIP_MATERL',
        'Maximum operating pressure': ('PIPE_MAOP', with_unit('kPa')), 'H2S content': ('H2S_CONT', with_unit('mol/kmol')), 'Environment': 'PIPE_ENVIR',
        'From': 'FROM_FAC', 'From location': 'FROM_LOC', 'To': 'TO_FAC', 'To location': 'TO_LOC', 'Segment length': ('SEG_LENGTH', with_unit('km')),
        'Permit approved': 'PERMT_APPR', 'Permit expires': 'PERMT_EXPI', 'Field centre': 'FLD_CTR_NM'})


def installations(s):
    d = s.read('installations', 'Pipeline_Installations_*.shp')
    return table(d, {
        'Type': 'INSTA_TYPE', 'Licence': 'LICINSTNO', 'Company': 'BA_NAME', 'Status': 'PLINSTATUS', 'Substance': 'SUBSTANCE1',
        'H2S content': ('H2S_CONT', with_unit('mol/kmol')), 'Power': ('POWER', with_unit('')), 'Location': 'INST_LOCAT',
        'Permit approved': 'PERM_APPR', 'Permit expires': 'PERM_EXPIR', 'Field centre': 'FLD_CENTRE'})


def wells(s):
    d = s.read('wells', '*.gdb', layer='ST37_Surface_Hole_NAD83_10TM_AEP_Forest')
    return table(d, {
        'Licence': 'Well_Licence_Number', 'Licensee': 'Licensee', 'Licence status': ('Licence_Status', lambda v: text(v).replace('Re-entered', 'Re-Entered')),
        'Status date': ('Licence_Status_Date', ymd), 'Surface location': 'Licence_Surface_Location_Label', 'Spud date': ('Spud_Date', ymd),
        'Final drill date': ('Most_Recent_Final_Drill_Date', ymd), 'Category': 'Energy_Devlpmt_Category_Type'})


def abandoned(s):
    d = s.read('abandoned', 'Abandoned Well Map_*.shp')
    cols = {'Licence': 'Licence', 'Licensee': 'Licensee', 'Status': 'Status', 'Fluid': ('Fluid', lambda v: text(v).capitalize()), 'Surface location': 'SurfLoc'}
    main = table(d, cols, **{'Location source': 'Licensed surface location'})
    # The AER lists some wells again at a corrected position. Show those points too, marked as such.
    r = s.read('revised', 'Revised_Abandoned_Well_Locations_*.shp')
    known = main.drop(columns='geometry').drop_duplicates('Licence').set_index('Licence')
    r['key'] = [text(v) for v in r['Licence_No']]
    rev = known.reindex(r['key']).fillna('').reset_index(names='Licence')
    rev['Location source'] = 'Revised location (AER)'
    rev = gpd.GeoDataFrame(rev, geometry=r.geometry.values, crs=4269)
    return pd.concat([main, rev[main.columns]], ignore_index=True)


def facilities(s):
    d = s.read('facilities', 'ST102_Facility_*.shp')
    return table(d, {
        'Name': 'FAC_NAME', 'Facility ID': 'FAC_ID', 'Operator': 'OPERATOR', 'Licensee': 'LICENSEE', 'Licence': 'LIC_NUMBER', 'Type': 'FAC_SUB_TY',
        'Licence category': 'EDCT_DESCR', 'Status': 'FAC_STATUS', 'Location source': 'LOC_SOURCE'})


INCIDENT = {
    'Incident': 'INCIDEN_NO', 'Date': 'INCI_DATE', 'Reported': 'NOTIF_DATE', 'Completed': 'COMPLE_DAT', 'Location': 'LOCATION', 'Licensee': 'LICENSEE',
    'Licence': 'LICENCE_NO', 'Source': 'SOURCE', 'Cause category': 'CAUSE_CATG', 'Cause': 'CAUSE_TYPE'}


def releases(s):
    d = s.read('incidents', 'Release_Incidents_*.shp')

    def substances(r):
        out = []
        for i in range(1, 8):
            if blank(getattr(r, f'SUB_REL_{i}')):
                continue
            unit = text(getattr(r, f'VOL_UNIT_{i}'))
            vol, rec = text(getattr(r, f'VOL_REL_{i}')), text(getattr(r, f'VOL_REC_{i}'))
            out.append(text(getattr(r, f'SUB_REL_{i}')) + (f': {vol} {unit} released' if vol else '') + (f', {rec} {unit} recovered' if rec else ''))
        return '; '.join(out)
    return table(d, {**INCIDENT, 'Failure': 'FAIL_TYPE', 'Spread off site': 'OFFSITE', 'Sensitive area': 'SENSI_AREA', 'Environment affected': 'ENV_AFFECT',
                     'Wildlife affected': 'WILD_AFFEC', 'Area affected': 'AREA_AFFEC', 'Public affected': 'PUB_AFFECT', 'Cleanup completed': 'CLEANUP_DA',
                     'Injuries': ('INJURY', with_unit('')), 'Fatalities': ('FATALITY', with_unit('')), 'Pipeline licence': 'PIPE_LIC', 'Pipeline line': 'PIPE_NUM'},
                 **{'Substances': [substances(r) for r in d.itertuples()]})


def complaints(s):
    d = s.read('incidents', 'Complaints_Incidents_*.shp')

    def concerns(r):
        pairs = [(text(getattr(r, f'CONCERCAT{i}')), text(getattr(r, f'CONCERTYP{i}'))) for i in range(1, 8)]
        return '; '.join(': '.join(x for x in p if x) for p in pairs if any(p))
    return table(d, INCIDENT, **{'Concerns': [concerns(r) for r in d.itertuples()]})


def coal(s):
    # The files do not define the other codes, so they are shown as codes.
    stat = {'A': 'Abandoned', 'S': 'Code S', 'O': 'Code O'}
    kind = {'SU': 'Surface', 'SS': 'Code SS'}
    m = s.read('coal', 'Coal_Mines_*.shp')
    p = s.read('coal', 'Coal_Permits_*.shp')
    code = lambda names: lambda v: names.get(text(v), text(v))
    a = table(m, {'Mine': 'MINE_NAME', 'Mine number': 'MINE_NO', 'Owner': 'MINE_OWNER', 'Type': 'MINE_TYPE', 'Method': 'MINE_METH', 'Status': ('MINE_STAT', code(stat)),
                  'Outline': ('GRAPHIC_TY', lambda v: 'Symbol only, extent not mapped' if text(v) == 'Symbol' else 'Mapped'), 'Comments': 'COMMENTS'}, **{'Record': 'Mine', 'Permit': ''})
    b = table(p, {'Mine': 'MINE_NAME', 'Mine number': 'MINE_NO', 'Owner': 'MINE_OWNER', 'Type': ('MINE_TYPE', code(kind)), 'Method': 'MINE_METH', 'Status': ('MINE_STAT', code(stat)),
                  'Permit': 'PERMIT_NO'}, **{'Record': 'Permit', 'Outline': '', 'Comments': ''})
    return pd.concat([b[a.columns], a], ignore_index=True)


def rtf(s):
    d = s.read('rtf', 'PLA_APPROVED_*.shp')
    return table(d, {'Disposition': 'Disp_Num', 'Purpose': 'Disp_Purp', 'Activity': 'Disp_Acti', 'Company': 'Company', 'Approved': ('Appr_Date', ymd),
                     'Expires': ('Exp_Date', ymd), 'Area': ('Disp_Area', with_unit('ha')), 'Plan number': 'Plan_Num'})


def schemes(s):
    cols = {'Scheme': 'SCHEME_NO', 'Kind': 'SCHEME_TYP', 'Holder': 'APP_HOLDER', 'Name': 'SCHE_NAME', 'Field': 'PROD_FIELD', 'Pool': 'PROD_POOL'}
    more = {'Method': 'SCH_SUB_TY', 'Description': 'SCH_DESCRI', 'Status code': 'SCH_STATUS', 'Termination date': 'TERM_DATE'}
    parts = []
    for pat in ('Conventional ER*.shp', 'In Situ*.shp', 'Mineable*.shp', 'PBR*.shp'):
        d = s.read('schemes', pat)
        for src in more.values():
            c = src[0] if isinstance(src, tuple) else src
            if c not in d and not pat.startswith(('Conv', 'In')):
                d[c] = None
        parts.append(table(d, {**cols, **more}))
    return pd.concat(parts, ignore_index=True)


def oilsands(s):
    a = s.read('schemes', 'Oil Sands Areas*.shp')
    b = s.read('schemes', 'Surface Mineable*.shp')
    a = table(a, {'Name': ('Area_Name', lambda v: text(v).replace('RiverArea', ' River').replace('LakeArea', ' Lake').replace('Area', '').strip() + ' Oil Sands Area')}, Kind='Oil sands area')
    b = table(b, {}, Name=['Surface Mineable Area'] * len(b), Kind='Surface mineable area')
    return pd.concat([a, b], ignore_index=True)


def fields(s):
    return table(s.read('orders', 'Field_region.shp'), {'Field': 'FIELD_NAME', 'Field code': 'FIELD_ID', 'Order date': 'DATE'})


def strikes(s):
    return table(s.read('orders', 'Strike_region.shp'), {'Strike area': 'AREA_NAME', 'Area code': 'AREA_ID', 'Order date': 'DATE'})


def pools(s):
    return table(s.read('orders', 'Pool_region.shp'), {'Pool': 'POOL_NAME', 'Field': 'FIELD_NAME', 'Pool code': 'POOL_ID', 'Discovery well': 'WELL',
                                                       'Pay top': ('PAY_TOP', with_unit('m')), 'Pay base': ('PAY_BASE', with_unit('m')), 'Order date': 'DATE'})


def subsurface(s):
    a = table(s.read('orders', 'Subsurface_Orders.shp'), {'Name': 'Order_Name', 'Order': 'Order_Numb', 'Order document': 'Board_Orde'}, Kind='Subsurface order')
    b = table(s.read('orders', 'Development_Entity_Areas.shp'), {'Name': 'NAME', 'Description': 'DESCRIPT'}, Kind='Development entity')
    c = table(s.read('orders', 'ControlWells.shp'), {'Name': 'Unique_Wel', 'Coal zone': 'Coal_Zone', 'Control well': 'Control_We', 'Desorption': 'Desorption', 'Interval top': ('Interval_T', with_unit('m')),
                                                     'Interval base': ('Interval_B', with_unit('m')), 'Licensee': 'Licensee'}, Kind='Control well zone')
    return pd.concat([a, b, c], ignore_index=True)


def areas(s):
    return table(s.read('areas', 'AER_Operational_Areas.shp'), {'Name': 'Field_Oper'})


# name: (function, ZIPs used (the first gives the date), split into cells, simplification in degrees)
LAYERS = {
    'pipelines': (pipelines, ['pipelines'], True, 0.00001),
    'installations': (installations, ['installations'], False, 0),
    'wells': (wells, ['wells'], True, 0),
    'abandoned': (abandoned, ['abandoned', 'revised'], True, 0),
    'facilities': (facilities, ['facilities'], True, 0),
    'releases': (releases, ['incidents'], True, 0),
    'complaints': (complaints, ['incidents'], True, 0),
    'coal': (coal, ['coal'], False, 0.00002),
    'rtf': (rtf, ['rtf'], True, 0.00001),
    'schemes': (schemes, ['schemes'], False, 0.00002),
    'oilsands': (oilsands, ['schemes'], False, 0.0001),
    'fields': (fields, ['orders'], False, 0.00002),
    'strikes': (strikes, ['orders'], False, 0.00002),
    'pools': (pools, ['orders'], True, 0.00002),
    'subsurface': (subsurface, ['orders'], False, 0.0001),
    'areas': (areas, ['areas'], False, 0.001),
}


# ── Writing ───────────────────────────────────────────────────────────────────
def path_ints(coords):
    q = np.rint(np.asarray(coords)[:, :2] * SCALE).astype(int)
    step = np.diff(q, axis=0)
    keep = np.concatenate([[True], (step != 0).any(axis=1)])
    q = q[keep]
    return np.concatenate([q[:1], np.diff(q, axis=0)]).ravel().tolist()


def geometry_json(g):
    kind = g.geom_type
    if kind == 'Point':
        return [round(g.x * SCALE), round(g.y * SCALE)]
    parts = list(getattr(g, 'geoms', [g]))
    if kind.endswith('LineString'):
        return [path_ints(p.coords) for p in parts]
    return [path_ints(r.coords) for p in parts for r in [p.exterior, *p.interiors]]


def write(name, d, split, tolerance, date):
    total = len(d)
    d = d[~(d.geometry.isna() | d.geometry.is_empty)]
    if tolerance:
        d = d.assign(geometry=shapely.simplify(d.geometry.values, tolerance, preserve_topology=True))
    d = d.explode(index_parts=False) if d.geom_type.eq('MultiPoint').any() else d
    west, south, east, north = d.total_bounds
    if west < -121 or east > -109 or south < 48 or north > 61:
        raise SystemExit(f'{name}: coordinates fall outside Alberta ({d.total_bounds})')
    columns = [c for c in d.columns if c != 'geometry']
    cells, used = {}, {}
    boxes = d.geometry.bounds.to_numpy()
    values = d[columns].fillna('').to_numpy().tolist()
    for geom, box, row in zip(d.geometry.values, boxes, values):
        while row and row[-1] == '':
            row.pop()
        rec = [geometry_json(geom), *row]
        key = zlib.crc32(json.dumps(rec).encode())
        while key in used:      # exact duplicates and rare checksum clashes
            key += 1
        used[key] = True
        rec.insert(0, key)
        if split:
            x0, y0, x1, y1 = int(box[0] // CELL_X), int(box[1] // CELL_Y), int(box[2] // CELL_X), int(box[3] // CELL_Y)
            for x in range(x0, x1 + 1):
                for y in range(y0, y1 + 1):
                    if x0 == x1 and y0 == y1 or geom.intersects(shapely.box(x * CELL_X, y * CELL_Y, (x + 1) * CELL_X, (y + 1) * CELL_Y)):
                        cells.setdefault(f'{x}_{y}', []).append(rec)
        else:
            cells.setdefault('all', []).append(rec)
    folder = OUT / name
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    size = 0
    for key, recs in cells.items():
        recs.sort(key=lambda r: r[0])
        # One record per line keeps the changes small in git.
        body = '[' + ',\n'.join(json.dumps(r, ensure_ascii=False, separators=(',', ':')) for r in recs) + ']\n'
        (folder / f'{key}.json').write_text(body, encoding='utf-8')
        size += len(body.encode())
    print(f'{name}: {total} records, {total - d.index.nunique()} without a location, {len(cells)} files, {size / 1e6:.1f} MB')
    return {'fileDate': date, 'columns': columns, 'records': total, 'unmapped': total - d.index.nunique(), 'cells': sorted(cells) if split else None}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--only', default='')
    ap.add_argument('--cache', type=pathlib.Path)
    a = ap.parse_args()
    names = a.only.split(',') if a.only else list(LAYERS)
    if a.cache:
        a.cache.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        src = Source(pathlib.Path(tmp), a.cache)
        for name in names:
            fn, zips, split, tolerance = LAYERS[name]
            d = fn(src).reset_index(drop=True)
            if not len(d):
                raise SystemExit(f'{name}: the AER file is empty; the old copy was kept')
            entry = write(name, d, split, tolerance, src.date(zips[0]))
            index_file = OUT / 'index.json'
            index = json.loads(index_file.read_text()) if index_file.exists() else {'cell': [CELL_X, CELL_Y], 'layers': {}}
            index['layers'][name] = entry
            index_file.write_text(json.dumps(index, separators=(',', ':'), sort_keys=True) + '\n')


if __name__ == '__main__':
    main()
