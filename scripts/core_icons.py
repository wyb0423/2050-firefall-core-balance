"""Build and verify the dedicated postwar law and remediation icons."""
import argparse
import csv
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
import struct

from pdx_script import ROOT

SOURCE = ROOT.parent / 'ffpa-art-src/2050-firefall-core-balance/icons'
MANIFEST = ROOT / 'docs/core_icons.tsv'
TRAITS = ('nuclear_ruins', 'nuclear_meltdown', 'nuclear_fallout', 'petrochem_toxic_severe',
          'petrochem_toxic', 'hydro_collapse', 'irrigation_decay', 'farmland_degradation')


def specs():
    # Each batch is the approved preview directory, not the last file of that name.
    for name in ('emergency_rationing', 'provisional_council', 'in_kind_requisition',
                 'provisional_tenure', 'local_defense_corps', 'primary_care_clinics'):
        yield 'law_ffpa_' + name, 'law', 'law_' + name, 302, '2026-12-24-02'
    for name in TRAITS:
        yield 'state_trait_ffpa_env_' + name, 'state_trait', 'env_' + name, 150, '2026-12-24-02'
    for kind in ('hazmat', 'hydro'):
        name = f'env_{kind}_station'
        yield 'building_ffpa_' + name, 'building', name, 256, '2026-12-25-03'
        for level in (1, 2, 3):
            name = f'{kind}_{level}'
            yield 'pm_ffpa_env_' + name, 'production_method', 'pm_' + name, 104, '2026-12-24-03'
    yield 'je_ffpa_env_journal', 'event', 'env_remediation', 150, '2026-12-24-03'


ICONS = {key: (f'gfx/interface/icons/{group}_icons/ffcb_{name}.dds', size, batch)
         for key, group, name, size, batch in specs()}


def check_dds(data, size, key):
    levels = size.bit_length()
    assert data[:4] == b'DDS ' and len(data) == 128 + 4 * sum(
        (size >> n) ** 2 for n in range(levels)), (key, 'incomplete mip chain')
    assert struct.unpack_from('<7I', data, 4) == (124, 0x2100f, size, size, size * 4, 0, levels), key
    assert struct.unpack_from('<9I', data, 76) == (
        32, 0x41, 0, 32, 0xff0000, 0xff00, 0xff, 0xff000000, 0x401008), (key, 'not BGRA32')
    alpha = data[131:128 + size * size * 4:4]
    assert min(alpha) == 0 and max(alpha) == 255, (key, 'lost transparency or opaque artwork')


@lru_cache(maxsize=1)
def receipts():
    with MANIFEST.open(encoding='utf-8') as stream:
        rows = list(csv.DictReader(stream, delimiter='\t'))
    assert len(rows) == len(ICONS) == 23 and {r['object'] for r in rows} == ICONS.keys()
    for field in ('path', 'png_sha256', 'dds_sha256'):
        assert len({r[field] for r in rows}) == len(rows), ('duplicate icon', field)
    return {r['object']: r for r in rows}


def check_icon(roots, key, obj):
    """Check the effective script binding and reject even a byte-identical later override."""
    path, size, batch = ICONS[key]
    field = 'texture' if key.startswith('pm_') else 'icon'
    assert obj[field].strip('"') == path, (key, obj[field], path)
    providers = [root for root in roots if (root / path).is_file()]
    assert providers == [ROOT], (key, 'expected exclusive Core provider', providers)
    data = (providers[-1] / path).read_bytes()
    check_dds(data, size, key)
    row = receipts()[key]
    assert (row['path'], row['batch'], row['dds_sha256']) == (path, batch, sha256(data).hexdigest()), key


def build(source, check):
    # Only rebuilding from external PNGs requires Pillow. Gameplay checks use the shipped DDS.
    from PIL import Image
    from build_opening_art import encode_dds

    lines = ['object\tbatch\tpng_sha256\tpath\tdds_sha256']
    outputs = {}
    for key, (path, size, batch) in ICONS.items():
        png = source / (Path(path).stem + '.png')
        with Image.open(png) as image:
            if image.format != 'PNG' or image.mode != 'RGBA' or image.size != (1254, 1254):
                raise ValueError(f'Unexpected icon master: {png}')
            data = encode_dds(image, size, size)
        check_dds(data, size, key)
        outputs[ROOT / path] = data
        lines.append('\t'.join((key, batch, sha256(png.read_bytes()).hexdigest(), path,
                                sha256(data).hexdigest())))
    if len(outputs) != 23 or len(set(outputs.values())) != 23:
        raise ValueError('Expected 23 distinct icons')
    outputs[MANIFEST] = ('\n'.join(lines) + '\n').encode('utf-8')
    for file, data in outputs.items():
        if not file.is_file() or file.read_bytes() != data:
            if check:
                raise SystemExit(f'Stale icon output: {file.relative_to(ROOT)}')
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(data)
    print('PASS: 23 dedicated icons, BGRA32, complete mip chains and source manifest')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--src', type=Path, default=SOURCE)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    build(args.src, args.check)
