#!/usr/bin/env python3
"""Check publication fixture inventory, hashes, spans, artifacts, and ordering."""
from __future__ import annotations
import hashlib, json, re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "ir-contract"))
from check_semantics import canonical_bytes, load_json
from check_relations import validate_endnotes, validate_graph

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
                if not (case/target).is_file():
                    if case.name=='component-missing-asset' and target=='missing.png': continue
                    fail(f'{case.name}: missing asset: {target}')
        if case.name=='component-missing-asset' and (case/'missing.png').exists(): fail('component-missing-asset fixture asset must remain absent')
        for source_path in sources:
            for target in re.findall(r'Wiki\s*\{\s*target:\s*"([^"]+)"', source_path.read_text(encoding='utf-8')):
                if target not in page_ids: fail(f'{case.name}: missing wiki page: {target}')
        expected_path = case/'expected.json'
        case=expected_path.parent; expected=json.loads(expected_path.read_text(encoding='utf-8'))
        diagnostics=expected['diagnostics']
        allowed={'exit_code','diagnostics','artifacts'} | ({'page_path','page_url','asset_output','asset_url'} if expected.get('exit_code')==0 else set())
        if not {'exit_code','diagnostics'}<=set(expected)<=allowed or not isinstance(diagnostics,list): fail(f'{case.name}: expectation schema')
        if expected['exit_code'] not in (0,1): fail(f'{case.name}: invalid exit code')
        if expected['exit_code']==1:
            if not diagnostics or any(d.get('code','').startswith('W') for d in diagnostics): fail(f'{case.name}: failure diagnostics must be errors')
        elif any(not d.get('code','').startswith('W') for d in diagnostics): fail(f'{case.name}: success diagnostics must be warnings')
        artifacts=expected.get('artifacts', [])
        if expected['exit_code']==0 and 'artifacts' not in expected: fail(f'{case.name}: success lacks artifact inventory')
        if expected['exit_code']==1 and 'artifacts' in expected: fail(f'{case.name}: failure has success artifacts')
        if not isinstance(artifacts,list) or artifacts!=sorted(set(artifacts)) or any(not isinstance(name,str) or Path(name).name!=name or not name.endswith('.json') for name in artifacts): fail(f'{case.name}: invalid artifact inventory')
        loaded={}
        for name in artifacts:
            path=case/'expected'/name
            if not path.is_file(): fail(f'{case.name}: missing expected artifact: {name}')
            data=path.read_bytes(); value=load_json(data,str(path))
            if data!=canonical_bytes(value): fail(f'{case.name}: noncanonical expected artifact: {name}')
            loaded[name]=value
        if loaded and set(loaded) not in ({'dependencies.json','sources.json'},{'body.json','dependencies.json','sources.json'}): fail(f'{case.name}: dependency and source expectations must be paired, with optional body')
        if 'body.json' in loaded:
            body=loaded['body.json']
            if (set(body)!={'format','page','blocks','endnotes'} or body.get('format')!='bloodmark-body/1'
                    or not isinstance(body.get('page'),str) or not body['page']
                    or not isinstance(body.get('blocks'),list) or not isinstance(body.get('endnotes'),list)):
                fail(f'{case.name}: invalid body artifact')
            validate_endnotes(body)
        if {'dependencies.json','sources.json'}<=set(loaded):
            graph=loaded['dependencies.json']; registry=loaded['sources.json']
            if graph.get('format')!='bloodmark-dependencies/1' or registry.get('format')!='bloodmark-sources/1': fail(f'{case.name}: artifact format')
            validate_graph(graph,registry)
            for edge in graph['edges']:
                for span in (edge['at'],*edge['include_chain']):
                    relative=Path(span['path'])
                    if relative.is_absolute() or '..' in relative.parts: fail(f'{case.name}: invalid artifact span path')
                    source=case/relative
                    if not source.is_file() or not 0<=span['start']<=span['end']<=len(source.read_bytes()): fail(f'{case.name}: invalid artifact span')
        prior=None
        for d in diagnostics:
            if set(d)!={'code','path','start','end','message','span_text'}: fail(f'{case.name}: diagnostic shape')
            path=Path(d['path'])
            if path.is_absolute() or '..' in path.parts or path.suffix != '.bmark': fail(f'{case.name}: invalid diagnostic path')
            diag_source=(case/path).read_bytes()
            if not re.fullmatch(r'[EW][A-Z]+',d['code']) or not isinstance(d['message'],str) or not d['message']: fail(f'{case.name}: invalid diagnostic')
            if (expected['exit_code']==0) != d['code'].startswith('W'): fail(f'{case.name}: diagnostic severity disagrees with exit code')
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
            if artifacts!=['dependencies.json','sources.json']: fail('route artifact inventory')
            edge=loaded['dependencies.json']['edges'][0]
            if edge['relation']!='uses_asset' or edge['at']!={'path':'source.bmark','start':169,'end':242}: fail('asset occurrence span')
            if (case/'source.bmark').read_bytes()[169:242]!=b'Figure { src: "asset:img/a & \xe9\x9b\xaa%20.png", alt: "Snow", caption: "Image" }': fail('asset occurrence bytes')
        if case.name=='heading-ids':
            if expected.get('page_path')!='journal/ids/index.html': fail('heading id route expectation')
            if artifacts!=['body.json','dependencies.json','sources.json']: fail('heading id artifact inventory')
            ids=[block.get('id') for block in loaded['body.json']['blocks'] if block.get('kind')=='heading']
            if ids!=['ids','caf-2024','2-fast-2-furious','hello','world','a-b','d'*64]: fail('heading id expectations')
        if case.name=='external-url-warnings':
            if expected.get('page_path')!='journal/external/index.html': fail('external warning route expectation')
            if artifacts!=['dependencies.json','sources.json']: fail('external warning artifact inventory')
            if ([d['code'] for d in diagnostics]!=['WEXTERNAL','WEXTERNAL']
                    or [d['message'] for d in diagnostics]!=['external URL is unverified']*2
                    or [d['span_text'] for d in diagnostics]!=['https://example.com/a','mailto:user@example.com']): fail('external warning expectations')
        if case.name=='component-hostile-text':
            if expected.get('page_path')!='journal/hostile/index.html': fail('hostile text route expectation')
            block=loaded['body.json']['blocks'][1]
            if block!={'kind':'callout','style':'warning','text':'A & B < C > D','title':'<script>alert(1)</script>'}: fail('hostile text expectation')
    print(f'{len(records)} fixture files pass integrity checks')
if __name__=='__main__':
    try: main()
    except (OSError,ValueError,KeyError,TypeError,UnicodeError) as exc:
        print(f'publication fixture integrity failed: {exc}',file=sys.stderr); sys.exit(1)
