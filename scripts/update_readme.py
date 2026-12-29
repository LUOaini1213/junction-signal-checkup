"""把 results/ 里的数写进 README.md。--check 只核对，不一致就报错。"""
import re
import sys

from common import RESULTS, ROOT, read
from checkup import config as C


def pc(x, n=0):
    return f'{x * 100:.{n}f}%'


def maybe(name):
    f = RESULTS / name
    return read(f) if f.exists() else None


def table(samp, digits=1):
    rows = ['| 办法 | 说对 | 说错 | 没给建议 | 开口的比例 | 说错占开口的比例 |', '|---|---|---|---|---|---|']
    for k, v in samp.items():
        a = v['all'] if 'all' in v else v
        rows.append(f"| {k.replace(' N ', f' {C.LEAST_CARS} ')} | {a['right']:,} | {a['wrong']:,} | {a['silent']:,} "
                    f"| {pc(a['spoke_share'])} | {'没开过口' if a['wrong_share'] is None else pc(a['wrong_share'], digits)} |")
    rows += ['', '「谁停得最久就给谁」每个路口每次只说一句，所以总数不同。同一批车反复抽，这些次数不是互相独立的证据。']
    return '\n'.join(rows)


def spoke(a):
    return a['right'] + a['wrong']


def exam_text():
    r, samp = read(RESULTS / 'exam_peachtree_report.json'), read(RESULTS / 'exam_peachtree_sampling.json')
    ind = read(RESULTS / 'independent_check.json')
    v, a, g, t = r['verdict'], r['methods']['按周期算'], r['green_start'], r['truth_count']
    b, rng = r['methods']['满 N 辆才说'], r['range95']['按周期算']
    wrong_at = [u for u, x in samp['按周期算']['by_unit'].items() if sum(z['wrong'] for z in x.values())]
    assert t['short'] == 0 and wrong_at == ['P-1245|P11|NB|T']           # 下面的话是照着这个结果写的，变了要重写
    over = [k for k, x in samp['满 N 辆才说']['by_rate'].items() if (x['wrong_share'] or 0) > C.PASS_LINE]
    assert over == ['0.3']
    x, y = ind['redraw_wrong_share']['按周期算'], ind['redraw_wrong_share'][f'满 {C.LEAST_CARS} 辆才说']
    lines = ['## 在亚特兰大的考试（只跑了一次）', '',
             f"规则冻结以后，由另一个没有参与开发的 AI 助手在 Peachtree 街跑了一次。{r['units']} 个能判断的方向和时段，标准答案是："
             f"{t['short']} 个绿灯不够，{t['spare']} 个有空，{t['unsure']} 个说不准。", '',
             '**先说最要紧的：这里没有一个方向真的绿灯不够。** 所以「看到多少辆车才敢说绿灯不够」，亚特兰大没有考到，'
             f"只看到它一次都没有乱喊（说了 {a['said_short']} 次）。真正考到的只有「绿灯有空」这一句。", '',
             f"按事先写好的及格线（说错不超过开口次数的 5%），按周期算**{'及格' if v['cycle_rule_passes'] else '没有及格'}**："
             f"开口 {spoke(a):,} 次，说错 {a['wrong']:,} 次（{pc(a['wrong_share'], 1)}）。但是 {pc(1 - a['spoke_share'])} 的时候它没给建议。",
             '', table({k: {'all': z} for k, z in r['methods'].items()}, 2), '',
             f"- 这 {a['wrong']} 次错全在同一个方向（第 11 街北向直行，12:45 到 13:00）。把方向整组重抽，说错比例的 95% 范围是 "
             f"{pc(rng[0])} 到 {pc(rng[1])}：只有 {r['units']} 个方向，还说不准真正的错误率有多高。",
             f"- **简单办法赢了，但是踩着线过的。** 「满 {C.LEAST_CARS} 辆才说」也及格，开口的次数多一倍，按事先写死的办法该推荐它。"
             f"可是它开口 {spoke(b):,} 次错 {b['wrong']} 次，是 {pc(b['wrong_share'], 2)}；30% 那一档单看是 "
             f"{pc(samp['满 N 辆才说']['by_rate']['0.3']['wrong_share'], 1)}，超了线。",
             f"- 考完以后又换了 {ind['redraws']} 组随机数重抽（不改变成绩）：「满 {C.LEAST_CARS} 辆才说」有 {y['over_5_percent']} 组超过 5%，"
             f"按周期算 {x['over_5_percent']} 组，最高 {pc(x['highest'], 1)}。所以工具里现在用的还是按周期算。这是考完以后的选择，不是事先定的。", '',
             '| 看得到的车 | 按周期算：开口的比例 | 按周期算：说错占开口的比例 |', '|---|---|---|',
             *[f"| {pc(float(k))} | {pc(z['spoke_share'], 1)} | {'没开过口' if z['wrong_share'] is None else pc(z['wrong_share'], 1)} |"
               for k, z in r['cycle_rule_by_rate'].items()], '',
             f"**只看车推算绿灯几点亮**：和官方变灯记录比，{g['found']} 次平均差 {g['mean_abs_s']} 秒，{pc(g['within_2s'])} 差在 2 秒以内，"
             f"最多差 {g['worst_s']} 秒，另有 {g['missed']} 次推不出来。", '',
             f"**复核**：另写了一份不引用本项目代码的程序，从原始文件重算。{ind['exam_directions']} 个方向的周期数、没放完几轮、有富余几轮、车数和标准答案，"
             f"{ind['same_as_exam']} 个全部一样；绿灯开始时刻的误差也一样。见 `scripts/independent_check.py`。"]
    en = (f"In the one-time test on Peachtree Street, Atlanta (2006) no direction truly lacked green, so the \"not enough green\" message "
          f"was not tested there. For \"green to spare\", the tool spoke {spoke(a):,} times and was wrong {a['wrong']} times "
          f"({pc(a['wrong_share'], 1)}; the limit fixed in advance was 5%), and gave no advice {pc(1 - a['spoke_share'])} of the time. "
          f"The simple 15-car rule spoke twice as often and also passed, but only just ({pc(b['wrong_share'], 2)}); with {ind['redraws']} other "
          f"random draws it went over the limit {y['over_5_percent']} times.")
    return '\n'.join(lines), en


def questions_text():
    out = []
    t = read(RESULTS / 'dev_questions_score.json')['total']
    e, x = read(RESULTS / 'explain_dev_summary.json'), read(RESULTS / 'exam_questions_score.json')
    z, n = read(RESULTS / 'after_exam.json')['sealed_after_looking'], read(RESULTS / 'exam_numbers.json')
    m, k, o = x['model_checked'], x['rules'], x['model_only']
    two = m['by_group']['two_calls'][1] + m['by_group']['call_and_decline'][1]
    assert m['by_group']['two_calls'][0] == k['by_group']['two_calls'][0] == m['by_group']['call_and_decline'][0] == k['by_group']['call_and_decline'][0] == 0
    out.append(f"**听懂问题，大模型输给了关键词规则。** 封存的 {x['n']} 道新题（题和标准答案由另一个 AI 助手写，开发时没看过）只答一次："
               f"关键词规则对 {k['right']} 道，大模型加程序核对 {m['right']} 道，只用大模型 {o['right']} 道。"
               f"按事先写好的办法，推荐：{x['recommend']}。")
    out.append(f"开发时自己试的 {t['n']} 道题，规则对 {t['rules']} 道，大模型加程序核对 {t['model_checked']} 道。封存题的分数低这么多，"
               '说明开发题出得太顺着规则了。主要错在：')
    out.append('\n'.join([
        f"- 一句话问两件事的有 {two} 道，两种办法都没有一道做全。工具一次只能查一个路口、一个时段。",
        '- 「纽约 14 街下午四点堵不堵」，两种办法都拿亚特兰大 14 街的数来回答。这是最不该犯的错。',
        '- 「查下 10 街，打错了，是 11 街」，两种办法都查了 10 街。',
        '- 问「停车多久」，关键词规则以为在问哪里能停车，没有回答。',
        '- 问「明天会不会堵」，大模型照样拿旧数据回答。']))
    out.append(f"看过这些题以后改了规则：说到别的城市就说没有数据，改过口的听后一个，一句话问两个路口就先反问。同一批题再算一次，规则对 {z['rules']['right']} 道、"
               f"大模型加程序核对 {z['model_checked']['right']} 道，拿错路口数字来回答的一道都没有了。**这是看过考题之后的数，不算成绩。**")
    p, w = n['plain_wording'], n['tool_wording']
    out.append(f"**改错的数字拦得住，但是它只认自己的说法。** 封存的 {n['n']} 种改法，改错的句子 {p['changed_blocked']} 句全部拦下。"
               f"同样 {n['n']} 句没改错的：照工具自己的固定说法写，{w['correct_passed']} 句都放行；换成平常的说法（例如「平均每辆停 24 秒」），"
               f"{p['correct_passed']} 句放行，全被当成错的拦下。拦错了就换成固定模板，不会说错数，只是话有点死板。")
    out.append(f"写说明这一步，开发时让大模型写了 {e['n']} 条，{e['model']} 条一次通过核对。写出来的和固定模板差不多，其实不用大模型也行。")
    return '\n\n'.join(out)


def values():
    samp, ch = read(RESULTS / 'lankershim_sampling.json'), read(RESULTS / 'choose_rule.json')
    units = [u for u in read(RESULTS / 'lankershim_units.json') if u['status'] == 'ok']
    need, cars = read(RESULTS / 'needed_cycles.json'), read(RESULTS / 'cars_needed.json')
    gs, mut = read(RESULTS / 'green_start.json'), maybe('mutation.json') or {'n': 0, 'caught': 0}
    tam = read(RESULTS / 'tamper_dev.json')
    truth = [u['truth'] for u in units]
    hard = 'L-0845|L2|SB|L'
    curve = cars[hard]['curve']
    a, b, w = samp['按周期算'], samp['满 N 辆才说'], samp['谁停得最久就给谁']['all']
    ex, en = exam_text()
    rep = read(RESULTS / 'exam_peachtree_report.json')
    pt, lk_spoke = rep['methods']['按周期算'], pc(a['all']['spoke_share'])
    ind = read(RESULTS / 'independent_check.json')
    return {
        'headline': (f"规则在洛杉矶定好、写死，再拿亚特兰大考一次：它开口 {spoke(pt):,} 次，说错 {pt['wrong']} 次（{pc(pt['wrong_share'], 1)}，"
                     f"及格线 5%）；{pc(1 - pt['spoke_share'])} 的时候它不给建议，说「车太少」或「说不准」。"),
        'need_short_9': need['9'][0], 'need_spare_9': need['9'][1], 'lk_units': len(units), 'draws': C.DRAWS,
        'lk_short': truth.count('short'), 'lk_spare': truth.count('spare'), 'lk_unsure': truth.count('unsure'),
        'methods_table': table(samp), 'lk_spoke': lk_spoke,
        'lk_by_rate': '，'.join(f"{pc(float(r))} 的车时 {pc(v['spoke_share'])}" for r, v in a['by_rate'].items()),
        'hard_all': cars[hard]['all_cars'], 'hard_half': next(c['cars'] for c in curve if c['short'] >= 0.5),
        'hard_90': next(c['cars'] for c in curve if c['short'] >= 0.9),
        'hard_10': pc(a['by_unit'][hard]['0.1']['said_short'] / a['by_unit'][hard]['0.1']['n']),
        'longest_wrong': pc(w['wrong_share']), 'least': C.LEAST_CARS, 'by_count_spoke': pc(b['all']['spoke_share']),
        'by_count_worst': pc(max(ch['table'][f'{h}|N={C.LEAST_CARS}']['worst_case'] for h in '甲乙')),
        'cycle_worst': pc(max(ch['table'][f'{h}|a={C.ALPHA}']['worst_case'] for h in '甲乙'), 1),
        'exam_section': ex, 'exam_en': en, 'gs_n': gs['found'], 'gs_err': gs['mean_abs_s'], 'gs_2s': pc(gs['within_2s']),
        'gs_miss': gs['missed'], 'tamper_n': tam['n'], 'tamper_blocked': tam['blocked'],
        'questions_section': questions_text(), 'n_tests': mut.get('tests', 0), 'mut_n': mut['n'], 'mut_caught': mut['caught'],
        'mut_missed': len(mut.get('first_run_missed', [])), 'mut_exam': mut.get('exam_n', 0),
        'mut_exam_missed': len(mut.get('exam_first_missed', [])), 'redraws': ind['redraws'],
    }


def render():
    v = values()
    src = (ROOT / 'docs' / 'README.src.md').read_text(encoding='utf-8')
    out = re.sub(r'\{\{(\w+)\}\}', lambda m: str(v[m.group(1)]), src)
    return out


if __name__ == '__main__':
    t, f = render(), ROOT / 'README.md'
    if '--check' in sys.argv:
        if not f.exists() or f.read_text(encoding='utf-8') != t:
            sys.exit('README.md 和 results/ 对不上，请跑 python scripts/update_readme.py')
        print('README.md 里的数和 results/ 一致')
    else:
        f.write_text(t, encoding='utf-8', newline='\n')
        print('README.md 写好了，', len(t), '字')
