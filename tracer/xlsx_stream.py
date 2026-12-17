"""Read a large .xlsx sheet row by row with the standard library only (December 18, 2026): the Labor Department's visa
disclosure files are 60 to 120 MB zipped and over 500 MB of XML, far too big to load. Rows come out as {column letters:
text}; the caller maps letters to names from the header row. Shared strings are loaded (small in these files); the sheet
is streamed and each row is dropped once read. Dates stay as the sheet stores them (Excel serial numbers): excel_date()."""
import datetime, re, zipfile
import xml.etree.ElementTree as ET

NS = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'


def excel_date(v):
    """'46295' or '46295.5' (days since 1899-12-30) or an ISO-like string -> 'YYYY-MM-DD', else ''"""
    s = str(v or '').strip()
    if re.fullmatch(r'\d{4}-\d{2}-\d{2}.*', s): return s[:10]
    m = re.fullmatch(r'(\d{1,2})/(\d{1,2})/(\d{4}).*', s)
    if m: return f'{m.group(3)}-{int(m.group(1)):02d}-{int(m.group(2)):02d}'
    try: n = float(s)
    except ValueError: return ''
    if not 20000 < n < 80000: return ''
    return (datetime.date(1899, 12, 30) + datetime.timedelta(days=int(n))).isoformat()


def rows(path, sheet=None):
    z = zipfile.ZipFile(path)
    shared = []
    if 'xl/sharedStrings.xml' in z.namelist():
        with z.open('xl/sharedStrings.xml') as f:
            for _, el in ET.iterparse(f):
                if el.tag == NS + 'si':
                    shared.append(''.join(t.text or '' for t in el.iter(NS + 't'))); el.clear()
    name = sheet or sorted(n for n in z.namelist() if re.fullmatch(r'xl/worksheets/sheet\d+\.xml', n))[0]
    with z.open(name) as f:
        parent = None
        for ev, el in ET.iterparse(f, events=('start', 'end')):
            if ev == 'start':
                if el.tag == NS + 'sheetData': parent = el
                continue
            if el.tag != NS + 'row': continue
            out = {}
            for c in el:
                col = re.match(r'[A-Z]+', c.get('r') or '')
                if not col: continue
                t, v = c.get('t'), c.find(NS + 'v')
                if t == 's': val = shared[int(v.text)] if v is not None and v.text else ''
                elif t == 'inlineStr': val = ''.join(x.text or '' for x in c.iter(NS + 't'))
                else: val = v.text if v is not None and v.text else ''
                if val != '': out[col.group()] = val
            yield out
            if parent is not None: parent.clear()               # drop the rows read so far: memory stays flat


def records(path):
    """each data row as {header name: text}"""
    head = None
    for r in rows(path):
        if head is None: head = {col: name.strip() for col, name in r.items()}; continue
        yield {head[c]: v for c, v in r.items() if c in head}
