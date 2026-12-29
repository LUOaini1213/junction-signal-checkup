"""按 dev_fix.json 整理 gemma3:4b 写的开发题，得到 dev_gemma.jsonl。"""
import json

from common import ROOT, read

Q = ROOT / 'data' / 'questions'
fix = read(Q / 'dev_fix.json')
out = []
for line in (Q / 'dev_raw.jsonl').read_text(encoding='utf-8').splitlines():
    r = json.loads(line)
    f = fix.get(r['id'], {})
    if not f.get('drop'):
        out.append(json.dumps({**r, **f.get('set', {})}, ensure_ascii=False))
(Q / 'dev_gemma.jsonl').write_text('\n'.join(out) + '\n', encoding='utf-8', newline='\n')
print(len(out), '道')
