"""证明测试真的会报错：故意改坏关键代码，每次只改一处，看有没有测试变红。结果存进 results/mutation.json。

    python scripts/mutate.py --part 0/2     分两份同时跑（另一份是 1/2），断了能接着跑
    python scripts/mutate.py --merge        都跑完以后合起来

在 data/work/ 下的副本里改，不动原来的代码。每次先确认没改坏的副本是全绿的，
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

WORK = ROOT / 'data' / 'work'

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

# 考官另外想的 30 处，和上面的不重样。冻结的那一版漏了其中 10 处，都在读原始文件和默认值这些地方；
# 补了 tests/test_load.py。最后 4 处针对考完才加的代码。
EXAM_N, EXAM_FIRST_MISSED = 30, ['左转和右转的编号写反', '中午的车配上了下午的灯', '第 14 街的编号写成了没有灯的第 13 街',
                                 '绕回来的车也当成当时过线', '黄灯秒数抄错', '亚特兰大两个时段的变灯记录对调', '体检单默认用了全部车辆',
                                 '一辆车往前蹭也当成绿灯亮了', '网页里的钟点写错', '洛杉矶的钟差一小时']
M += [
    ('checkup/load.py', "DIRCODE = {'EB': 1, 'NB': 2, 'WB': 3, 'SB': 4}",
     "DIRCODE = {'EB': 1, 'NB': 4, 'WB': 3, 'SB': 2}", '南北方向的编号写反'),
    ('checkup/load.py', "{1: 'T', 2: 'L', 3: 'R'}",
     "{1: 'T', 2: 'R', 3: 'L'}", '左转和右转的编号写反'),
    ('checkup/config.py', "'base': 1163018600, 'file': '1245-0100'",
     "'base': 1163018600, 'file': '0400-0415'", '中午的车配上了下午的灯'),
    ('checkup/config.py', "'P14': {'name': '第 14 街', 'en': '14th St', 'int_id': 5,",
     "'P14': {'name': '第 14 街', 'en': '14th St', 'int_id': 4,", '第 14 街的编号写成了没有灯的第 13 街'),
    ('checkup/config.py', "'section': {'NB': 3, 'SB': 4}, 'report': '12th'",
     "'section': {'NB': 4, 'SB': 3}, 'report': '12th'", '第 12 街南北两段路写反'),
    ('checkup/load.py', "d['car'] = d.part.astype('i4') * 100000 + d.Vehicle_ID",
     "d['car'] = d.Vehicle_ID", '两个时段编号相同的车并成一辆'),
    ('checkup/load.py', "r.loc[(r.cross < r.seen) | (r.cross > r.left + 10), ['cross', 'move']] = np.nan",
     "pass", '绕回来的车也当成当时过线'),
    ('checkup/signals.py', "YELLOW = {87: {2: 3.5, 6: 3.5",
     "YELLOW = {87: {2: 3.9, 6: 3.9", '黄灯秒数抄错'),
    ('checkup/signals.py', "('SB', 'L'): 1, ('NB', 'L'): 5}",
     "('SB', 'L'): 5, ('NB', 'L'): 1}", '两个左转用了对方的绿灯'),
    ('checkup/signals.py', "m.insert(0, 'part', part)\n",
     "m.insert(0, 'part', 1 - part)\n", '亚特兰大两个时段的变灯记录对调'),
    ('checkup/cycles.py', "(out.end >= period['start'])",
     "(out.end >= 0)", '后一时段把前一时段的周期也算进来'),
    ('checkup/cycles.py', "spare = -queued.after_end.max()",
     "spare = -queued.after_end.min()", '富余时间按最早的车算'),
    ('checkup/cycles.py', "(p.direction == direction) & (p.move == move)]",
     "(p.direction == direction)]", '右转车也算进来'),
    ('checkup/config.py', "MIN_CARS_ALL = 10",
     "MIN_CARS_ALL = 1 ", '车很少的方向也参加考核'),
    ('checkup/decide.py', "for x in range(m, min(bad, n) + 1)",
     "for x in range(m + 1, min(bad, n) + 1)", '概率少算一项'),
    ('checkup/decide.py', "if n_cars < least or n == 0:",
     "if n < least or n == 0:", '满 15 辆数成了满 15 个周期'),
    ('checkup/experiment.py', "round(float(wrong.sum() / spoke.sum()), 4) if spoke.any() else None}\n\n\ndef tally_longest",
     "round(float(wrong.sum() / n), 4) if spoke.any() else None}\n\n\ndef tally_longest", '说错的比例除以了全部次数'),
    ('checkup/experiment.py', "np.quantile(x, [0.025, 0.975])",
     "np.quantile(x, [0.25, 0.75])", '95% 范围写成了 50% 范围'),
    ('checkup/cards.py', "seen = unit['cars'][unit['cars'].car.isin(picked)]",
     "seen = unit['cars']", '停车时间用了没看到的车'),
    ('checkup/cards.py', "return (first, -c.get('m_fail', 0)",
     "return (-first, -c.get('m_fail', 0)", '清单倒着排'),
    ('checkup/tools.py', "def write_checkup(junction, period, direction=None, share=0.2):",
     "def write_checkup(junction, period, direction=None, share=1.0):", '体检单默认用了全部车辆'),
    ('checkup/route.py', "从南向北|南往北|南进口|南口|northbound",
     "从南向北|南往北|北进口|北口|northbound", '南进口认成往南'),
    ('checkup/words.py', "    for w in NEVER:\n        if w in t:",
     "    for w in NEVER:\n        if False:", '不查「能省多少时间」这类话'),
    ('checkup/words.py', "if d != WAY[card['direction']] and d in t:",
     "if False:", '不查方向写错'),
    ('checkup/greenstart.py', "FOLLOW = 5.0",
     "FOLLOW = 500.0", '一辆车往前蹭也当成绿灯亮了'),
    ('scripts/exam.py', "if ok(y) and y['spoke_share'] > x['spoke_share']:",
     "if ok(y) and y['spoke_share'] < x['spoke_share']:", '推荐反了'),
    ('scripts/build_page.py', "return f'{s // 3600:02d}:{s % 3600 // 60:02d}'",
     "return f'{s // 3600:02d}:{s % 60:02d}'", '网页里的钟点写错'),
    ('scripts/exam.py', "if got['action'] != gold['action']:\n        return False",
     "if False:\n        return False", '反问和拒绝不算分也给对'),
    ('checkup/config.py', "SLACK = 15.0 ",
     "SLACK = 5.0  ", '有富余的界线放松'),
    ('checkup/load.py', "LANK_T0 = 1118935680000",
     "LANK_T0 = 1118932080000", '洛杉矶的钟差一小时'),
    ('checkup/route.py', "    if re.search(ELSEWHERE, t):",
     "    if False:", '别的城市的 14 街也当成亚特兰大的'),
    ('checkup/route.py', "    if len({j for _, j in street_hits(t)}) > 1:",
     "    if False:", '问两个路口时挑一个硬答'),
    ('checkup/route.py', "    if find_intent(q) == 'other':\n        return settle",
     "    if False:\n        return settle", '模型没听出改灯和预测时，程序不拦'),
    ('scripts/score_sealed.py', "if parts > 1 and not ask and got <= want",
     "if parts > 1 and not ask", '答错了路口也给对一半'),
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


def main(limit=None, part=(0, 1)):
    k, of = part
    f = WORK / f'mutation_part{k}.json'
    old = json.loads(f.read_text(encoding='utf-8')) if f.exists() else {'rows': []}
    commit = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=ROOT, check=True, capture_output=True, text=True).stdout.strip()
    rows = old['rows'] if old.get('commit') == commit else []
    done = {(r['file'], r['what']) for r in rows}
    box = WORK / f'mutant{k}'
    todo = [m for i, m in enumerate(M) if i % of == k and (m[0], m[3]) not in done][:limit]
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
        save(f, {'commit': commit, 'rows': rows})
    shutil.rmtree(box, ignore_errors=True)
    print('这一份还剩', sum(i % of == k for i in range(len(M))) - len(rows))


def merge():
    """把几份合起来，存进 results/mutation.json。"""
    parts = [json.loads(f.read_text(encoding='utf-8')) for f in sorted(WORK.glob('mutation_part*.json'))]
    if len({p['commit'] for p in parts}) != 1:
        raise SystemExit('几份不是在同一次提交上跑的')
    got = {(r['file'], r['what']): r for p in parts for r in p['rows']}
    rows = [got[m[0], m[3]] for m in M]                      # 少一处就报错
    r = subprocess.run([sys.executable, '-m', 'pytest', '-q', '--collect-only'], cwd=ROOT, capture_output=True, text=True,
                       encoding='utf-8', errors='replace')
    n = int(re.search(r'(\d+) tests? collected', r.stdout).group(1))
    save(RESULTS / 'mutation.json', {'commit': parts[0]['commit'], 'n': len(rows), 'caught': sum(x['caught'] for x in rows), 'tests': n,
                                     'first_run_missed': FIRST_RUN_MISSED, 'exam_n': EXAM_N, 'exam_first_missed': EXAM_FIRST_MISSED,
                                     'rows': rows})
    print(len(rows), '处，变红', sum(x['caught'] for x in rows), '，测试', n, '个')


if __name__ == '__main__':
    a = sys.argv
    if '--merge' in a:
        merge()
    else:
        main(int(a[a.index('--limit') + 1]) if '--limit' in a else None,
             tuple(map(int, a[a.index('--part') + 1].split('/'))) if '--part' in a else (0, 1))
