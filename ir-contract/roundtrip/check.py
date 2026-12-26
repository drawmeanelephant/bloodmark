#!/usr/bin/env python3
"""Check the hand-authored roundtrip artifacts and their original byte spans."""
import sys
from pathlib import Path

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from check_semantics import canonical_bytes, load_json, verify_bytes
from check_relations import validate_endnotes, validate_graph

case = Path(__file__).resolve().parent
load = lambda p: load_json(p.read_bytes(), str(p))
schema = load(ROOT / 'schema.json')
Draft202012Validator.check_schema(schema)
validator = Draft202012Validator(schema)
artifacts = {}
for name in ('body', 'provenance', 'sources', 'dependencies'):
    path = case / (name + '.json')
    artifacts[name] = load(path)
    validator.validate(artifacts[name])
    assert path.read_bytes() == canonical_bytes(artifacts[name]), name
verify_bytes((case / 'body.json').read_bytes(), (case / 'provenance.json').read_bytes())
validate_graph(artifacts['dependencies'], artifacts['sources'])
validate_endnotes(artifacts['body'])
page = (case / 'inputs/pages/roundtrip.bmark').read_bytes()
fragment = (case / 'inputs/includes/detail.bmark').read_bytes()
assert b'\r\n' in page and page.replace(b'\r\n', b'').find(b'\n') == -1
assert page[138:185] == 'Heading { level: 1, id: "cafe", text: "Café" }'.encode()
assert page[176:183] == '"Café"'.encode()
assert fragment[87:111] == 'Text { text: "naïve " }'.encode()
assert fragment[113:139] == b'Text { text: "line\\nfin" }'
assert fragment[100:109] == '"naïve "'.encode()
assert fragment[126:137] == b'"line\\nfin"'
entries = {entry['pointer']: entry['origins'] for entry in artifacts['provenance']['entries']}
record = {'path': 'pages/roundtrip.bmark', 'start': page.index(b'Document {'), 'end': page.rindex(b'}') + 1}
for pointer in ('', '/format'):
    assert entries[pointer] == [{'span': record, 'include_chain': []}]
chain = entries['/blocks/1'][0]['include_chain']
assert len(chain) == 1
include = chain[0]
assert include['path'] == 'pages/roundtrip.bmark'
assert page[include['start']:include['end']] == b'Include { path: "includes/detail.bmark" }'
assert artifacts['dependencies']['edges'][0]['at'] == include
for pointer, expected in [('/blocks/1/children/0', [(87, 111), (113, 139)]),
                          ('/blocks/1/children/0/kind', [(87, 111), (113, 139)]),
                          ('/blocks/1/children/0/text', [(100, 109), (126, 137)])]:
    origins = entries[pointer]
    assert [(o['span']['start'], o['span']['end']) for o in origins] == expected
    assert all(o['span']['path'] == 'includes/detail.bmark' and o['include_chain'] == chain for o in origins)
assert artifacts['body']['blocks'][1]['children'][0]['text'] == 'naïve line\nfin'
# Decoded UTF-8 byte ranges: literal scalar bytes share the scalar's source span;
# the decoded LF maps to both bytes of the original escape.
assert fragment[103:105] == 'ï'.encode()
assert fragment[131:133] == b'\\n'
assert 'ï'.encode() == fragment[103:105]
assert [(fragment[a:b]) for a, b in [(127, 128), (128, 129), (129, 130), (130, 131), (131, 133), (133, 134), (134, 135), (135, 136)]] == [b'l', b'i', b'n', b'e', b'\\n', b'f', b'i', b'n']
assert [(103, 105), (103, 105)] == [(103, 105) for _ in 'ï'.encode()]
for entry in artifacts['provenance']['entries']:
    for origin in entry['origins']:
        for s in [origin['span'], *origin['include_chain']]:
            data = {'pages/roundtrip.bmark': page, 'includes/detail.bmark': fragment}[s['path']]
            assert 0 <= s['start'] <= s['end'] <= len(data)
print('PASS schema, canonical bytes, semantic pair, relations, and source spans')
