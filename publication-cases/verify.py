#!/usr/bin/env python3
"""Check publication fixture inventory, hashes, spans, and diagnostic ordering."""
from __future__ import annotations
import hashlib, json, re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent

def fail(message): raise ValueError(message)
def main():
    manifest=json.loads((ROOT/'manifest.json').read_text(encoding='utf-8'))
    if set(manifest)!={'version','files'} or manifest['version']!=1: fail('manifest schema')
    records=manifest['files']; paths=[r['path'] for r in records]
    if paths != sorted(set(paths), key=lambda p:p.encode('utf-8')): fail('manifest paths duplicated or unsorted')
    found=sorted((p.relative_to(ROOT).as_posix() for p in (ROOT/'cases').rglob('*') if p.is_file()),key=lambda p:p.encode('utf-8'))
    if paths!=found: fail('manifest inventory differs')
    for rec in records:
        p=ROOT/rec['path']; data=p.read_bytes()
        if len(data)!=rec['size'] or hashlib.sha256(data).hexdigest()!=rec['sha256']: fail(f'hash/size mismatch: {rec["path"]}')
    case_dirs = sorted(p for p in (ROOT/'cases').iterdir() if p.is_dir())
    if not case_dirs: fail('no cases')
    for case in case_dirs:
        if not (case/'expected.json').is_file() or not (case/'source.bmark').is_file(): fail(f'{case.name}: missing expected.json or source.bmark')
        sources = sorted(case.rglob('*.bmark'))
        page_ids = set()
        for source_path in sources:
            source_text = source_path.read_text(encoding='utf-8')
            relative = source_path.relative_to(case).as_posix()
            kind = 'Fragment' if relative.startswith('includes/') else 'Document'
            if len(re.findall(r'\bconst\s+\w+\s*:', source_text)) != 1 or not re.match(rf'\s*const\s+\w+\s*:\s*{kind}\s*=\s*{kind}\s*\{{', source_text): fail(f'{case.name}: invalid source envelope: {relative}')
            if kind == 'Document':
                match = re.search(r'\bid:\s*"([^"]+)"', source_text)
                if not match: fail(f'{case.name}: missing page ID: {relative}')
                page_ids.add(match.group(1))
            for target in re.findall(r'Include\s*\{\s*path:\s*"([^"]+)"', source_text):
                if not (case/target).is_file(): fail(f'{case.name}: missing include: {target}')
            for target in re.findall(r'asset:([^"\n]+)', source_text):
                if not (case/target).is_file(): fail(f'{case.name}: missing asset: {target}')
        for source_path in sources:
            for target in re.findall(r'Wiki\s*\{\s*target:\s*"([^"]+)"', source_path.read_text(encoding='utf-8')):
                if target not in page_ids: fail(f'{case.name}: missing wiki page: {target}')
        expected_path = case/'expected.json'
        case=expected_path.parent; expected=json.loads(expected_path.read_text(encoding='utf-8'))
        diagnostics=expected['diagnostics']
        allowed={'exit_code','diagnostics'} | ({'page_path','page_url','asset_output','asset_url'} if case.name=='route-and-asset-url' else set())
        if set(expected)!=allowed or not isinstance(diagnostics,list): fail(f'{case.name}: expectation schema')
        if expected['exit_code'] not in (0,1): fail(f'{case.name}: invalid exit code')
        if bool(diagnostics)!=(expected['exit_code']==1): fail(f'{case.name}: exit code disagrees with diagnostics')
        prior=None
        for d in diagnostics:
            if set(d)!={'code','path','start','end','message','span_text'}: fail(f'{case.name}: diagnostic shape')
            path=Path(d['path'])
            if path.is_absolute() or '..' in path.parts or path.suffix != '.bmark': fail(f'{case.name}: invalid diagnostic path')
            diag_source=(case/path).read_bytes()
            if not re.fullmatch(r'E[A-Z]+',d['code']) or not isinstance(d['message'],str) or not d['message']: fail(f'{case.name}: invalid diagnostic')
            a,b=d['start'],d['end']; text=d['span_text'].encode('utf-8')
            if type(a) is not int or type(b) is not int or not 0<=a<=b<=len(diag_source): fail(f'{case.name}: invalid span')
            if diag_source[a:b]!=text: fail(f'{case.name}: span does not identify span_text')
            key=(d['path'].encode(),a,d['code'].encode(),d['message'].encode(),b)
            if prior is not None and key<prior: fail(f'{case.name}: diagnostics unsorted')
            prior=key
        if case.name=='route-and-asset-url':
            if expected.get('page_path')!='journal/first/index.html' or expected.get('page_url')!='/journal/first/': fail('route expectation')
            if expected.get('asset_output')!='_assets/img/a & 雪%20.png': fail('asset output expectation')
            if expected.get('asset_url')!='/_assets/img/a%20%26%20%E9%9B%AA%2520.png': fail('asset URL expectation')
    print(f'{len(records)} fixture files pass integrity checks')
if __name__=='__main__':
    try: main()
    except (OSError,ValueError,KeyError,TypeError,UnicodeError) as exc:
        print(f'publication fixture integrity failed: {exc}',file=sys.stderr); sys.exit(1)
