"""Print a sample page to PDF with Chrome, then replace the PDF's metadata with Indux Studio's (trust audit: the default
Creator field read "HeadlessChrome", which looks like a scraper). The metadata goes in as a standard incremental update,
so the file is not re-encoded and stays small.
Run: python3 engine/make_pdf.py "When sample/index.html" "When sample/When sample.pdf" "California Layoffs for When"
Needs Google Chrome (macOS path below).
"""
import re, subprocess, sys, tempfile, datetime
from pathlib import Path

CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
src, dst, title = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), sys.argv[3]
with tempfile.TemporaryDirectory() as prof:
    subprocess.run([CHROME, '--headless=new', '--disable-gpu', '--no-pdf-header-footer', '--virtual-time-budget=15000',
                    f'--user-data-dir={prof}', f'--print-to-pdf={dst}', src.as_uri()], check=True, capture_output=True)

data = dst.read_bytes()
if not data.endswith(b'\n'): data += b'\n'
prev = int(re.findall(rb'startxref\s+(\d+)', data)[-1])
trailer = re.findall(rb'trailer\s*<<(.*?)>>\s*startxref', data, re.S)[-1]
size = int(re.search(rb'/Size (\d+)', trailer).group(1))
root = re.search(rb'/Root (\d+ \d+ R)', trailer).group(1).decode()
def lit(s): return '(' + s.replace('\\', '\\\\').replace('(', '\\(').replace(')', '\\)') + ')'
now = datetime.datetime.now().strftime('D:%Y%m%d%H%M%S')
obj = (f'{size} 0 obj\n<< /Title {lit(title)} /Author (Indux Studio) /Creator (Indux Studio) /Producer (Indux Studio) '
       f'/Subject (Sample prepared from public filings) /CreationDate ({now}) /ModDate ({now}) >>\nendobj\n').encode('latin-1')
off = len(data); xref_at = off + len(obj)
tail = (f'xref\n{size} 1\n{off:010d} 00000 n \ntrailer\n<< /Size {size + 1} /Root {root} /Info {size} 0 R /Prev {prev} >>\n'
        f'startxref\n{xref_at}\n%%EOF\n').encode('latin-1')
dst.write_bytes(data + obj + tail)
print(dst, f'{dst.stat().st_size / 1024:.0f} KB', '| pages', len(re.findall(rb'/Type\s*/Page[^s]', data)))
