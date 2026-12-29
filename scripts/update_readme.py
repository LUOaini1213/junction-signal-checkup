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


def table(samp):
    rows = ['| 办法 | 说对 | 说错 | 没给建议 | 开口的比例 | 说错占开口的比例 |', '|---|---|---|---|---|---|']
    for k, v in samp.items():
        a = v['all'] if 'all' in v else v
        rows.append(f"| {k.replace(' N ', f' {C.LEAST_CARS} ')} | {a['right']:,} | {a['wrong']:,} | {a['silent']:,} "
                    f"| {pc(a['spoke_share'])} | {'没开过口' if a['wrong_share'] is None else pc(a['wrong_share'], 1)} |")
    rows += ['', '「谁停得最久就给谁」每个路口每次只说一句，所以总数不同。同一批车反复抽，这些次数不是互相独立的证据。']
    return '\n'.join(rows)


def exam_text():
    r = maybe('exam_peachtree_report.json')
    if not r:
        return ('## 在亚特兰大的考试\n\n**还没有考。** 规则冻结以后，由另一个人在亚特兰大 Peachtree 街的数据上只跑一次。'
                '及格线：说错不超过开口次数的 5%。', 'The one-time test on Peachtree Street, Atlanta has not been run yet.')
    v, a, g = r['verdict'], r['methods']['按周期算'], r['green_start']
    t, rng = r['truth_count'], r['range95']['按周期算']
    lines = ['## 在亚特兰大的考试（只跑了一次）', '',
             f"规则冻结以后，由另一个人在 Peachtree 街跑了一次。{r['units']} 个能判断的方向和时段，标准答案是："
             f"{t['short']} 个绿灯不够，{t['spare']} 个有空，{t['unsure']} 个说不准。", '',
             f"按事先写好的及格线（说错不超过开口次数的 5%）：按周期算 **{'及格' if v['cycle_rule_passes'] else '没有及格'}**。"
             f"推荐：{v['recommend']}。" + (f"单独看，{'、'.join(pc(float(x)) for x in v['rates_over_line'])} 这几档说错超过了 5%。" if v['rates_over_line'] else ''),
             '', table({k: {'all': x} for k, x in r['methods'].items()}), '',
             f"分开看按周期算：说「绿灯不够」{a['said_short']:,} 次，错 {a['wrong_short']:,} 次；说「绿灯有空」{a['said_spare']:,} 次，"
             f"错 {a['wrong_spare']:,} 次。" + (f"把方向整组重抽，说错比例的 95% 范围是 {pc(rng[0], 1)} 到 {pc(rng[1], 1)}。" if rng else ''), '',
             '| 看得到的车 | 开口的比例 | 说错占开口的比例 |', '|---|---|---|',
             *[f"| {pc(float(k))} | {pc(x['spoke_share'])} | {'没开过口' if x['wrong_share'] is None else pc(x['wrong_share'], 1)} |"
               for k, x in r['cycle_rule_by_rate'].items()], '',
             f"只用轨迹推算绿灯开始时刻：和官方记录比，{g['found']} 次平均差 {g['mean_abs_s']} 秒，{g['missed']} 次推不出来。"]
    en = (f"In the one-time test on Peachtree Street, Atlanta it was wrong in {'none' if a['wrong_share'] is None else pc(a['wrong_share'], 1)}"
          f" of the times it spoke, and spoke {pc(a['spoke_share'])} of the time.")
    return '\n'.join(lines), en


def questions_text():
    out = []
    d = maybe('dev_questions_score.json')
    if d:
        t = d['total']
        out.append(f"开发时试了 {t['n']} 道题（{d['gemma']['n']} 道由另一个本机模型 gemma3:4b 写，{d['hand']['n']} 道由 AI 助手写）："
                   f"关键词规则答对 {t['rules']} 道，大模型加程序核对 {t['model_checked']} 道，只用大模型 {t['model_only']} 道。"
                   '这些题在改规则和提示词的时候都看过，不能当成绩。大模型单独用常把方向填反、替人补上没说的时段，'
                   '所以路口、时段、方向都由程序再对一遍原话。'
                   + ('**到这一步，大模型没有比关键词规则强**：路口和时段就那么几个，规则已经够用。最后推荐哪个，看封存的新题。'
                      if t['model_checked'] <= t['rules'] else ''))
    e = maybe('explain_dev_summary.json')
    if e:
        out.append(f"让它写 {e['n']} 条说明，{e['model']} 条一次通过核对。不过写出来的和固定模板差不多，这一步其实不用大模型也行。")
    x = maybe('exam_questions_score.json')
    out.append(f"封存的 {x['n']} 道新题只答一次：大模型加程序核对 {x['model_checked']['right']} 道，关键词规则 {x['rules']['right']} 道。推荐：{x['recommend']}。"
               if x else '封存的新题还没有考。')
    return '\n'.join(out)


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
    spoke = pc(a['all']['spoke_share'])
    return {
        'headline': (f"在洛杉矶的数据上（规则就在这里定），把车随手抽掉、只留 2% 到 30%：它没说错过，但只在 {spoke} 的时候开口，"
                     '其余都说「车太少」或「说不准」。' + ('另一座城市的考试还没有跑。' if '还没有考' in ex else '另一座城市的考试结果见下面。')),
        'need_short_9': need['9'][0], 'need_spare_9': need['9'][1], 'lk_units': len(units), 'draws': C.DRAWS,
        'lk_short': truth.count('short'), 'lk_spare': truth.count('spare'), 'lk_unsure': truth.count('unsure'),
        'methods_table': table(samp), 'lk_spoke': spoke,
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
        'mut_missed': len(mut.get('first_run_missed', [])),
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
