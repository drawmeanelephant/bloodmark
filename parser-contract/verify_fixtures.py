#!/usr/bin/env python3
"""Verify frozen fixture inventory and structural integrity, not parser conformance."""
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent

def check(condition, detail):
    if not condition:
        raise ValueError(detail)

def valid_span(span, n):
    return (isinstance(span, list) and len(span) == 2 and
            all(type(x) is int for x in span) and 0 <= span[0] <= span[1] <= n)

def expand_repeat(value):
    check(isinstance(value, dict) and set(value) == {'repeat'}, 'invalid repeated string projection')
    repeat = value['repeat']
    check(isinstance(repeat, dict) and set(repeat) == {'text', 'count'} and
          type(repeat['text']) is str and type(repeat['count']) is int and
          0 <= repeat['count'] <= 1048576 and len(repeat['text'].encode('utf-8')) * repeat['count'] <= 1048576,
          'invalid repeated string projection')
    return repeat['text'] * repeat['count']

def expand_linear_map(value):
    check(isinstance(value, dict) and set(value) == {'linear_map'}, 'invalid linear map projection')
    linear = value['linear_map']
    check(isinstance(linear, dict) and set(linear) == {'start', 'stride', 'width', 'count'} and
          all(type(linear[key]) is int for key in linear) and
          0 <= linear['start'] <= 8388608 and 1 <= linear['stride'] <= 8388608 and
          1 <= linear['width'] <= 8388608 and 0 <= linear['count'] <= 1048576,
          'invalid linear map projection')
    return [[linear['start'] + i * linear['stride'],
             linear['start'] + i * linear['stride'] + linear['width']]
            for i in range(linear['count'])]

def node(value, source, parent=None):
    check(isinstance(value, dict), 'node must be object')
    kind = value.get('kind')
    check(valid_span(value.get('span'), len(source)), 'invalid node span')
    start, end = value['span']
    raw = source[start:end]
    if parent is not None:
        check(parent[0] <= start <= end <= parent[1], 'node escapes parent span')
    if kind == 'record':
        check(set(value) == {'kind', 'name', 'span', 'fields'}, 'record keys')
        check(raw.startswith(value['name'].encode('ascii')) and raw.endswith(b'}'), 'record extent')
        check(type(value['name']) is str and value['name'].isascii(), 'record name')
        prior_end = start + len(value['name'].encode('ascii'))
        for field in value['fields']:
            check(set(field) == {'name', 'name_span', 'value'}, 'field keys')
            check(valid_span(field['name_span'], len(source)), 'field span')
            a, b = field['name_span']
            check(type(field['name']) is str and field['name'].isascii(), 'field name')
            check(source[a:b] == field['name'].encode('ascii') and start < a < b < end, 'field spelling or extent')
            check(a >= prior_end, 'fields out of source order')
            node(field['value'], source, (b, end - 1))
            prior_end = field['value']['span'][1]
    elif kind == 'array':
        check(set(value) == {'kind', 'span', 'items'} and raw[:1] == b'[' and raw[-1:] == b']', 'array shape')
        prior_end = start + 1
        for item in value['items']:
            node(item, source, (start + 1, end - 1))
            check(item['span'][0] >= prior_end, 'array items out of source order')
            prior_end = item['span'][1]
    elif kind == 'string':
        check(set(value) == {'kind', 'span', 'value', 'map'} and raw[:1] == b'"' and raw[-1:] == b'"', 'string shape')
        if isinstance(value['value'], dict):
            value['value'] = expand_repeat(value['value'])
        if isinstance(value['map'], dict):
            value['map'] = expand_linear_map(value['map'])
        check(type(value['value']) is str and isinstance(value['map'], list), 'string projection shape')
        check(len(value['map']) == len(value['value'].encode('utf-8')), 'string map length')
        prior_start = prior_end = start + 1
        for span in value['map']:
            check(valid_span(span, len(source)) and start < span[0] < span[1] < end, 'string map span')
            check(span[0] >= prior_start and span[1] >= prior_end, 'string map is not source ordered')
            prior_start, prior_end = span
    elif kind == 'integer':
        check(set(value) == {'kind', 'span', 'value'} and raw.decode('ascii') == str(value['value']), 'integer shape')
    elif kind == 'boolean':
        check(set(value) == {'kind', 'span', 'value'} and raw == (b'true' if value['value'] is True else b'false') and type(value['value']) is bool, 'boolean shape')
    else:
        raise ValueError('unknown kind')

def main():
    manifest = json.loads((ROOT / 'manifest.json').read_text())
    check(set(manifest) == {'version', 'files'} and manifest['version'] == 1, 'manifest schema')
    files = sorted((ROOT / 'cases').glob('*.json'), key=lambda p: p.name.encode())
    check([p.name for p in files] == list(manifest['files']), 'fixture inventory differs')
    for path in files:
        data = path.read_bytes()
        check(hashlib.sha256(data).hexdigest() == manifest['files'][path.name], f'{path.name}: hash mismatch')
        fixture = json.loads(data)
        check(set(fixture) in ({'source', 'expect'}, {'source_hex', 'expect'}, {'source_parts', 'expect'}), f'{path.name}: fixture keys')
        if 'source' in fixture:
            source = fixture['source'].encode('utf-8')
        elif 'source_hex' in fixture:
            source = bytes.fromhex(fixture['source_hex'])
        else:
            parts = []
            for part in fixture['source_parts']:
                if isinstance(part, str):
                    parts.append(part.encode('utf-8'))
                else:
                    check(set(part) == {'text', 'count'} and isinstance(part['text'], str) and type(part['count']) is int and 0 <= part['count'] <= 8388609, 'invalid repeat')
                    parts.append(part['text'].encode('utf-8') * part['count'])
            source = b''.join(parts)
        expect = fixture['expect']
        if 'code' in expect:
            check(set(expect) == {'code', 'start', 'end'} and expect['code'] in {'EUTF8', 'ELEX', 'ESYNTAX', 'ELIMIT'}, f'{path.name}: diagnostic keys')
            check(valid_span([expect['start'], expect['end']], len(source)), f'{path.name}: diagnostic span')
        else:
            check(set(expect) == {'root', 'value'} and expect['root'] in {'DOCUMENT', 'FRAGMENT'}, f'{path.name}: root')
            node(expect['value'], source, (0, len(source)))
    print(f'{len(files)} frozen fixture files pass integrity checks')

if __name__ == '__main__':
    try:
        main()
    except (ValueError, TypeError, KeyError, UnicodeError, OSError) as exc:
        print(f'fixture integrity failed: {exc}', file=sys.stderr)
        sys.exit(1)
