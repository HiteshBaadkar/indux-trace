"""Writes the product logo files from common.PRODUCT_NAME, so a rename is one command:

    python3 brand/make_logo.py

  brand/logo.svg          on light backgrounds (the dashboard, the public page)
  brand/logo-on-dark.svg  on navy
  brand/icon.svg          the square app icon (a copy of tracer-icon.svg; the mark has no words)

Same mark and layout as tracer-logo.svg: the graph icon, the wordmark (the last word of PRODUCT_NAME in capitals, IBM Plex
Sans 700) and 'BY INDUX STUDIO'. The wordmark carries textLength with lengthAdjust='spacing', so a fallback font (when
IBM Plex Sans is not loaded, e.g. the SVG opened as an image) changes only the letter spacing and can't overflow the
440 x 120 box. The old tracer-* files stay as they are. Standard library only.
"""
import shutil, sys
from pathlib import Path
from xml.sax.saxutils import escape

B = Path(__file__).resolve().parent
sys.path.insert(0, str(B.parent / 'tracer'))
from common import PRODUCT_NAME  # noqa: E402

# IBM Plex Sans Bold advance widths per 1000 units (measured in Chrome from the Google Fonts build, December 2026)
ADV = {'A': 685, 'B': 667, 'C': 651, 'D': 697, 'E': 607, 'F': 585, 'G': 719, 'H': 724, 'I': 432, 'J': 559, 'K': 696, 'L': 530,
       'M': 819, 'N': 724, 'O': 714, 'P': 656, 'Q': 714, 'R': 674, 'S': 624, 'T': 584, 'U': 694, 'V': 650, 'W': 973, 'X': 673,
       'Y': 649, 'Z': 607, ' ': 236, '&': 721, '-': 403, '.': 310}
ADV.update({d: 600 for d in '0123456789'})

X0, MAX_SIZE, TRACK = 138, 52, 6 / 52        # wordmark start, the original size, letter spacing as a share of the size (6px at 52px)
RIGHT_EDGE = 440 - 40                         # keep at least 40 of the 440 units clear on the right


def wordmark(name=PRODUCT_NAME):
    """(text, font size, textLength) for the last word of the product name, sized to fit"""
    word = name.split()[-1].upper()
    units = sum(ADV.get(ch, 700) for ch in word) / 1000
    gaps = max(len(word) - 1, 0) * TRACK
    size = min(MAX_SIZE, (RIGHT_EDGE - X0) / (units + gaps))
    return word, round(size, 1), round(size * (units + gaps), 1)


MARK = ('<g transform="translate(26,22)"><path d="M9.2,59.8 L27.6,43.7 L48.3,39.1 L69.0,16.1" fill="none" stroke="{g}" stroke-width="3.68" '
        'stroke-linecap="round" stroke-linejoin="round" opacity=".55"/><circle cx="9.2" cy="59.8" r="4.83" fill="{g}"/><circle cx="27.6" cy="43.7" '
        'r="4.83" fill="{g}"/><circle cx="48.3" cy="39.1" r="4.83" fill="{g}"/><circle cx="69.0" cy="16.1" r="9.66" fill="#C99A3B"/><circle cx="69.0" '
        'cy="16.1" r="16.56" fill="none" stroke="#C99A3B" stroke-width="2.53" opacity=".45"/></g>')


def label(name=PRODUCT_NAME):
    """what screen readers hear for the logo"""
    return name if 'indux' in name.lower() else f'{name} by Indux Studio'


def svg(dark=False, name=PRODUCT_NAME):
    word, size, length = wordmark(name)
    ink, sub, grey = ('#E8ECF2', '#9AA4B4', '#9AA4B4') if dark else ('#0F1B2D', '#5D6574', '#8A94A6')
    font = "font-family:'IBM Plex Sans',Helvetica,Arial,sans-serif"
    return ''.join([
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 440 120" width="440" height="120">',
        f'<title>{escape(label(name))}</title>',
        '<rect width="440" height="120" fill="#0F1B2D"/>' if dark else '', '\n',
        MARK.format(g=grey), '\n',
        f'<text x="{X0}" y="72" textLength="{length}" lengthAdjust="spacing" style="{font};font-weight:700;font-size:{size}px" fill="{ink}">{escape(word)}</text>\n',
        f'<text x="141" y="96" style="{font};font-weight:500;font-size:13px;letter-spacing:2.6px" fill="{sub}">BY INDUX STUDIO</text></svg>\n'])


def main():
    (B / 'logo.svg').write_text(svg(False))
    (B / 'logo-on-dark.svg').write_text(svg(True))
    shutil.copyfile(B / 'tracer-icon.svg', B / 'icon.svg')
    word, size, length = wordmark()
    print(f'{PRODUCT_NAME}: wordmark {word} at {size}px, {length} wide (ends at {X0 + length:.0f} of 440) -> brand/logo.svg, logo-on-dark.svg, icon.svg')


if __name__ == '__main__':
    main()
