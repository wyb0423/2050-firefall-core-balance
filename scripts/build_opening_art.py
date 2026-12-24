"""Build the six local objective textures from the external full-bleed paintings."""
import argparse
import io
from pathlib import Path
import struct

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT.parent / 'ffpa-art-src' / ROOT.name / 'objectives'
TYPES = ('survivors', 'state_regimes', 'city_states')


def ui_mask(width, height, strip):
    """Blend the strip into the journal and keep the start card's rounded corners."""
    alpha = Image.new('L', (width, height))
    if strip:
        def fade(x):
            x = max(0, min(1, x))
            return x * x * (3 - 2 * x)

        xs = [min(fade(x / (0.42 * width)), fade((width - 1 - x) / (0.21 * width)))
              for x in range(width)]
        ys = [fade(min(y, height - 1 - y) / (0.21 * height)) for y in range(height)]
        alpha.putdata([round(192 * x * y) for y in ys for x in xs])
    else:
        ImageDraw.Draw(alpha).rounded_rectangle((1, 1, width - 2, height - 2), radius=18, fill=255)
    return alpha


def encode(path, strip):
    w, h = (1108, 300) if strip else (779, 1327)
    with Image.open(path) as master:
        if master.size != (w * 2, h * 2) or master.mode != 'RGB':
            raise ValueError(f'Unexpected master format: {path}')
        base = master.convert('RGBA')
    base.putalpha(ui_mask(*base.size, strip))
    return encode_dds(base, w, h, strip)


def encode_dds(base, w, h, strip=False):
    """Filter premultiplied pixels for each mip, then store straight alpha."""
    base = base.convert('RGBa')
    levels = max(w, h).bit_length()
    payload = bytearray()
    for i in range(levels):
        dims = max(1, w >> i), max(1, h >> i)
        image = base.resize(dims, Image.Resampling.LANCZOS).convert('RGBA')
        if strip:
            buf = io.BytesIO()
            image.save(buf, 'DDS', pixel_format='DXT5')
            raw = buf.getvalue()
            if raw[84:88] != b'DXT5':
                raise ValueError('Expected plain BC3 DDS')
            payload.extend(raw[128:])
        else:
            payload.extend(image.tobytes('raw', 'BGRA'))
    if strip:
        flags, pitch = 0xa1007, w * h
        fmt = (32, 4, b'DXT5', 0, 0, 0, 0, 0)
    else:
        flags, pitch = 0x2100f, w * 4
        fmt = (32, 0x41, bytes(4), 32, 0xff0000, 0xff00, 0xff, 0xff000000)
    header = (struct.pack('<4s7I', b'DDS ', 124, flags, h, w, pitch, 0, levels)
              + bytes(44) + struct.pack('<II4s5I', *fmt)
              + struct.pack('<5I', 0x401008, 0, 0, 0, 0))
    return header + payload


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--src', type=Path, default=SOURCE)
    args = parser.parse_args()
    for kind in TYPES:
        for variant, sub in [('portrait', 'icons/objectives'), ('strip', 'illustrations/journal')]:
            name = f'ffcb_{kind}_{variant}'
            out = ROOT / 'gfx/interface' / sub / (name + '.dds')
            data = encode(args.src / (name + '.png'), variant == 'strip')
            if not out.exists() or data != out.read_bytes():
                if args.check:
                    raise SystemExit(f'Stale opening art: {out}')
                out.parent.mkdir(exist_ok=True, parents=True)
                out.write_bytes(data)
    print('PASS 3 start cards and 3 journal illustrations')


if __name__ == '__main__':
    main()
