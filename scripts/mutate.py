"""证明测试真的会报错：故意改坏关键代码，每次只改一处，看有没有测试变红。结果存进 results/mutation.json。

    python scripts/mutate.py [--limit 6]     断了能接着跑

在 data/work/mutant/ 的副本里改，不动原来的代码。每次先确认没改坏的副本是全绿的，
免得别的原因变红也算数。
"""
import io
import json
import re
import shutil
import subprocess
import sys
import zipfile

from common import RESULTS, ROOT, save

# 第一次跑（2026-12-29）时这三处没有测试发现，补了测试以后整套重跑
FIRST_RUN_MISSED = ['不查写反的结论', '模型可以自己编路口', '对照办法的对错算反']

M = [
    ('checkup/cycles.py', "c.stop1 < end[k] - C.JOIN_BEFORE_END", "c.stop1 < end[k]", '最后几秒才停下的车也算没放完'),
    ('checkup/cycles.py', "limit = yel[k] + C.AFTER_YELLOW", "limit = end[k]", '黄灯过线也算没过去'),
    ('checkup/cycles.py', "margin >= C.SLACK and c.vmin >= C.FREE_SPEED", "margin >= C.SLACK", '减速通过的车也当成有富余'),
    ('checkup/cycles.py', "ok = (out.red >= 0)", "ok = (out.end >= 0)", '红灯不完整的周期也算'),
    ('checkup/cycles.py', "(out.end < period['end'])", "(out.end < period['end'] + 100)", '两个时段的周期重叠'),
    ('checkup/cycles.py', "if f >= nf:", "if f > nf:", '绿灯不够多要一个周期'),
    ('checkup/cycles.py', "s >= ns and f <= C.SPARE_MAX_FAIL", "s >= ns", '有两轮没放完还说有空'),
    ('checkup/cycles.py', "< C.MIN_VISIBLE_FT", "< 0", '看不到排队的方向也判断'),
    ('checkup/decide.py', "return comb(k - 2, m) / comb(k, m)", "return 0.0", '去掉「其实有两轮没放完」这一问'),
    ('checkup/decide.py', "need(k)[0] - 1, n, m_fail", "need(k)[0] - 2, n, m_fail", '说不够少要一个周期'),
    ('checkup/decide.py', "if m_fail == 0 else 1.0", "if True else 1.0", '亲眼看到没放完还说有空'),
    ('checkup/decide.py', "elif 'free' in kinds and 'late' not in kinds:", "elif 'free' in kinds:", '后面还有排队车也算有富余'),
    ('checkup/decide.py', "elif chance_spare(k, n, n) > a:", "elif n == 0:", '车太少时不说车太少'),
    ('checkup/config.py', "ALPHA = 0.02 ", "ALPHA = 0.20 ", '界线放松到 0.20'),
    ('checkup/signals.py', "end = end - getattr(r, f'g{through}') - YELLOW[node][ph] - ALLRED[node][ph]", "end = end - getattr(r, f'g{through}')", '左转绿灯忘了黄灯和全红'),
    ('checkup/signals.py', "q.loc[0, 'green'] = -1.0", "pass", '开头那段绿灯丢了，少一个周期'),
    ('checkup/signals.py', "if out and g - out[-1][2] <= gap:", "if False:", '中间没有红灯也拆成两个周期'),
    ('checkup/load.py', "d['t'] = d.Frame_ID / 10.0", "d['t'] = d.Frame_ID / 9.0", '时间单位读错'),
    ('checkup/sample.py', "picked = everyone[rng.random(len(everyone)) < rate]", "picked = everyone[rng.random(len(everyone)) < rate * 2]", '抽车比例翻倍'),
    ('checkup/words.py', "if DIGIT.search(rest):", "if False:", '不查数字'),
    ('checkup/words.py', "if m:\n        bad.append('有中文数字", "if False:\n        bad.append('有中文数字", '不查中文数字'),
    ('checkup/words.py', "if w != want and w in t:", "if False:", '不查写反的结论'),
    ('checkup/route.py', "        j = None                                       # 原话没提路口，模型自己补的", "        pass", '模型可以自己编路口'),
    ('checkup/route.py', "    if lack:", "    if False:", '缺路口也硬答'),
    ('checkup/tools.py', "sorted(got, key=rank_key)", "got", '清单不排序'),
    ('checkup/greenstart.py', "out.append(x - react)", "out.append(x)", '忘了减反应时间'),
    ('checkup/experiment.py', "wrong = spoke & (x.truth != 'short')", "wrong = spoke & (x.truth == 'short')", '对照办法的对错算反'),
    ('scripts/exam.py', "    if state['changed_since_frozen']:", "    if False:", '冻结后改过规则也照考'),
    ('scripts/exam.py', "and t['wrong_short'] <= C.PASS_LINE * t['said_short']", "", '不单看「绿灯不够」'),
]


def pytest_run(where):
    r = subprocess.run([sys.executable, '-m', 'pytest', '-q', '-x', '-p', 'no:cacheprovider'], cwd=where,
                       capture_output=True, text=True, encoding='utf-8', errors='replace')
    tail = r.stdout.strip().splitlines()[-1] if r.stdout.strip() else ''
    red = re.findall(r'^FAILED (\S+)|^ERROR (\S+)', r.stdout, re.M)
    return r.returncode, tail, [a or b for a, b in red]


def fresh(box, commit):
    """从某次提交取一份干净的副本。说明里的数按副本自己的 results/ 重写，免得因为变异记录本身变红。"""
    shutil.rmtree(box, ignore_errors=True)
    box.mkdir(parents=True)
    z = subprocess.run(['git', 'archive', '--format=zip', commit], cwd=ROOT, check=True, capture_output=True).stdout
    zipfile.ZipFile(io.BytesIO(z)).extractall(box)
    (box / 'results' / 'mutation.json').unlink(missing_ok=True)
    subprocess.run([sys.executable, 'scripts/update_readme.py'], cwd=box, check=True, capture_output=True)


def main(limit=None):
    f = RESULTS / 'mutation.json'
    old = json.loads(f.read_text(encoding='utf-8')) if f.exists() else {'rows': []}
    rows = [r for r in old['rows'] if any(r['what'] == m[3] and r['file'] == m[0] for m in M)]
    done = {(r['file'], r['what']) for r in rows}
    box = ROOT / 'data' / 'work' / 'mutant'
    todo = [m for m in M if (m[0], m[3]) not in done][:limit]
    commit = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=ROOT, check=True, capture_output=True, text=True).stdout.strip()
    if todo:
        fresh(box, commit)
        code, tail, red = pytest_run(box)
        if code != 0:
            raise SystemExit(f'没改坏的副本就不是全绿：{tail} {red}')
        print('没改坏的副本：', tail, flush=True)
    for path, a, b, what in todo:
        fresh(box, commit)
        g = box / path
        src = g.read_text(encoding='utf-8')
        if src.count(a) != 1:
            raise SystemExit(f'{path} 里找不到唯一的一处：{a}')
        g.write_text(src.replace(a, b), encoding='utf-8', newline='\n')
        code, tail, red = pytest_run(box)
        rows.append({'file': path, 'what': what, 'caught': code == 1, 'first_red': red[:1], 'pytest': re.sub(r' in [\d.]+s.*', '', tail)})
        print('变红' if code == 1 else '没发现', what, red[:1], flush=True)
        n = old.get('tests', 0)
        save(f, {'n': len(rows), 'caught': sum(r['caught'] for r in rows), 'tests': n, 'first_run_missed': FIRST_RUN_MISSED, 'rows': rows})
    shutil.rmtree(box, ignore_errors=True)
    left = len(M) - len(rows)
    if left == 0:
        r = subprocess.run([sys.executable, '-m', 'pytest', '-q', '--collect-only'], cwd=ROOT, capture_output=True, text=True,
                           encoding='utf-8', errors='replace')
        n = int(re.search(r'(\d+) tests? collected', r.stdout).group(1))
        save(f, {'n': len(rows), 'caught': sum(x['caught'] for x in rows), 'tests': n, 'first_run_missed': FIRST_RUN_MISSED, 'rows': rows})
    print('还剩', left)


if __name__ == '__main__':
    a = sys.argv
    main(int(a[a.index('--limit') + 1]) if '--limit' in a else None)
