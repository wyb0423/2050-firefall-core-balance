"""Read ordered Paradox tokens and resolve the AI tables used by the opening stack."""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]


def parse(path):
    return parse_text(path.read_text(encoding='utf-8-sig'), path)


def parse_text(text, path):
    tokens = re.findall(r'#[^\n]*|"(?:\\.|[^"\\])*"|[{}=]|[^\s{}=#"]+|"', text)
    result, stack = [], []
    current = result
    for token in tokens:
        assert token != '"', f'unterminated string in {path}'
        if token.startswith('#'):
            continue
        if token == '{':
            child = []
            current.append(child)
            stack.append(current)
            current = child
        elif token == '}':
            assert stack, path
            current = stack.pop()
        else:
            current.append(token)
    assert not stack, path
    return result


def entries(block):
    i = 0
    while i < len(block):
        key, op = block[i:i+2]
        i += 2
        if op in ('>', '<', '!', '?') and block[i] == '=':
            op += '='
            i += 1
        yield key, op, block[i]
        i += 1


def mapping(block):
    return {key: value for key, op, value in entries(block) if op == '='}


def merged(roots, directory='ai_strategies', targets=None, *, append_lists=()):
    # Resolve same-relative-path shadowing before applying targeted top-level
    # replacements and whole-child-table INJECT operations used by this stack.
    files = {}
    for root in roots:
        for p in sorted((root / 'common' / directory).glob('*.txt')):
            files[p.name] = p
    db = {}
    operations = [(p, key, value) for _, p in sorted(files.items())
                  for key, _, value in entries(parse(p))]
    # Whole-object AI replacements take precedence over field injections.
    # Within a phase keep the VFS filename order (stable sort).
    if directory == 'ai_strategies':
        operations.sort(key=lambda item: 2 if item[1].startswith(('REPLACE:', 'REPLACE_OR_CREATE:'))
                        else 1 if item[1].startswith('INJECT:') else 0)
    for p, key, value in operations:
        mode, sep, target = key.partition(':')
        if targets is not None and (target if sep else key) not in targets:
            continue
        if not sep:
            db[key] = mapping(value)
        elif mode == 'INJECT':
            assert target in db, (p, target)
            fields = mapping(value)
            # Tech & Res extends the bare PM/PMG lists. Keep named subtables
            # (including modifiers and AI weights) on the replacement path.
            for field in append_lists:
                if field in fields:
                    assert '=' not in fields[field], (p, target, field)
                    fields[field] = db[target].get(field, []) + fields[field]
            db[target].update(fields)
        elif mode in ('REPLACE', 'REPLACE_OR_CREATE'):
            assert mode == 'REPLACE_OR_CREATE' or target in db, (p, target)
            db[target] = mapping(value)
        else:
            raise AssertionError((p, key))
    return db
