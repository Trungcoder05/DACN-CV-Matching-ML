"""Render every final PDF page with PDFium, independent of the HTML preview.

Local verification dependencies: .cache/pdf-check (pypdfium2, pillow).
Only page previews are exported; embedded datasets are not rendered or extracted.
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / '.cache/pdf-check'))

import pypdfium2 as pdfium
from PIL import Image, ImageDraw


def verify(source, output):
    source = source.resolve()
    output.mkdir(parents=True, exist_ok=True)
    document = pdfium.PdfDocument(source)
    records, tiles = [], []
    try:
        for index in range(len(document)):
            page = document[index]
            bitmap = page.render(scale=1.5)
            picture = bitmap.to_pil().convert('RGB')
            # Count dark content, not the off-white background of the slide.
            histogram = picture.convert('L').histogram()
            dark = sum(histogram[:160])
            ratio = dark / (picture.width * picture.height)
            if ratio < 0.005:
                raise ValueError(f'Page {index + 1} appears blank ({ratio:.4%} dark pixels)')
            records.append({'page': index + 1, 'width': picture.width, 'height': picture.height,
                            'dark_pixel_fraction': round(ratio, 5)})
            if index in (0, 9, 10):
                picture.save(output / f'page_{index + 1:02}.png')
            picture.thumbnail((400, 283))
            tile = Image.new('RGB', (420, 315), 'white')
            tile.paste(picture, (10, 24))
            ImageDraw.Draw(tile).text((10, 7), f'Page {index + 1}', fill='black')
            tiles.append(tile)
            bitmap.close()
            page.close()
    finally:
        document.close()
    sheet = Image.new('RGB', (420 * 3, 315 * ((len(tiles) + 2) // 3)), '#dce4e0')
    for index, tile in enumerate(tiles):
        sheet.paste(tile, ((index % 3) * 420, (index // 3) * 315))
    sheet.save(output / 'all_pages.png')
    report = {'file': str(source), 'sha256': hashlib.sha256(source.read_bytes()).hexdigest(),
              'renderer': 'PDFium', 'pages': records, 'all_pages_have_visible_content': True}
    (output / 'pdf_render_validation.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps({'file': str(source), 'pages': len(records), 'all_pages_have_visible_content': True,
                      'contact_sheet': str(output / 'all_pages.png')}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('pdf', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    verify(args.pdf, args.output)
