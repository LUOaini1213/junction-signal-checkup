"""第 6 步：把结果装进一个网页文件 index.html。双击能打开，不联网也能用。"""
import json

from common import RESULTS, ROOT, read
from checkup import config as C
from checkup import tools, words


def clock(period, city, t):
    h, m = map(int, C.CITIES[city]['periods'][period]['clock0'].split(':'))
    s = h * 3600 + m * 60 + int(t)
    return f'{s // 3600:02d}:{s % 3600 // 60:02d}'


def city_block(cid, prefix):
    info = C.CITIES[cid]
    cards = read(RESULTS / f'cards_{cid}.json')
    units = {u['id']: u for u in read(RESULTS / f'{prefix}units.json') if u['status'] == 'ok'}
    samp = read(RESULTS / f'{prefix}sampling.json')
    need = read(RESULTS / ('cars_needed.json' if cid == 'lankershim' else f'{prefix}cars_needed.json'))
    for c in cards:
        if 'K' in c:
            c['text'] = words.template(c)
    truth = {}
    for uid, u in units.items():
        r = samp['按周期算']['by_unit'][uid]
        truth[uid] = {'truth': u['truth'], 'all_cars': u['n_cars'], 'curve': need[uid]['curve'],
                      'cycles': [{'kind': x['kind'], 'served': x['served'], 'left': x['left'],
                                  'clock': clock(u['period'], cid, x['end'])} for x in u['cycles']],
                      'draws': {k: {q: v[q] for q in ('said_short', 'said_spare', 'silent')} for k, v in r.items()}}
    rows = []
    for name, v in samp.items():
        a = v['all']
        rows.append({'name': name.replace(' N ', f' {C.LEAST_CARS} ') if 'N' in name else name,
                     'right': f"{a['right']:,}", 'wrong': f"{a['wrong']:,}", 'silent': f"{a['silent']:,}",
                     'wrong_share': '没开过口' if a['wrong_share'] is None else f"{a['wrong_share']:.{1 if cid == 'lankershim' else 2}%}"})
    n = len(units)
    note = (f"{info['name']}，{n} 个能判断的方向和时段，五档比例各抽 {C.DRAWS} 次，每个方向每次算一条。"
            '「谁停得最久就给谁」每个路口每次只说一句，所以总数不同。同一批车反复抽，这些次数不能当成互相独立的证据。')
    order = {u: i for i, u in enumerate(sorted({c['id'] for c in cards}))}
    from checkup.cards import rank_key
    cards.sort(key=lambda c: (c['share'], rank_key(c), order[c['id']]))
    return {'id': cid, 'name': info['name'], 'junctions': {k: {'name': j['name'], 'en': j['en']} for k, j in info['junctions'].items()},
            'periods': {k: p['name'] for k, p in info['periods'].items()}, 'cards': cards, 'truth': truth,
            'methods': {'rows': rows, 'note': note}}


def sealed_examples():
    """封存题里挑一道答对的、一道答错的，照实放。"""
    rows = {r['id']: r for r in map(json.loads, open(RESULTS / 'exam_questions.jsonl', encoding='utf-8'))}
    good, bad = rows['J20'], rows['J21']
    a, b = good['model_checked'], bad['model_checked']
    say = tools.TOOLS[a['tool']](a['junction'], a['period'], a['direction'])['text']
    assert (b['action'], b['junction']) == ('answer', 'P14')
    wrong = tools.TOOLS[b['tool']](b['junction'], b['period'], b['direction'])['text']
    return [{'question': good['question'], 'answer': say, 'how': '封存的考题，答对了：听出是第 11 街、下午四点、从南边来往北开的车。回答是固定模板。'},
            {'question': bad['question'], 'answer': wrong,
             'how': '封存的考题，答错了：问的是纽约，它拿亚特兰大 14 街的数来回答。考完以后改了规则，现在会说没有数据。'}]


def exam_lines():
    """网页上「考得怎么样」那一栏。数都从 results/ 里来。"""
    r, q, n = (read(RESULTS / f) for f in ('exam_peachtree_report.json', 'exam_questions_score.json', 'exam_numbers.json'))
    a, b, t = r['methods']['按周期算'], r['methods']['满 N 辆才说'], r['truth_count']
    ind = read(RESULTS / 'independent_check.json')['redraw_wrong_share']
    assert t['short'] == 0
    return [
        f"亚特兰大 {r['units']} 个能判断的方向和时段里，没有一个真的绿灯不够。所以「绿灯不够」这句话没有考到，只考到「绿灯有空」。",
        f"按周期算：开口 {a['right'] + a['wrong']} 次，说错 {a['wrong']} 次（{a['wrong_share']:.1%}，及格线 5%）。{1 - a['spoke_share']:.0%} 的时候它没给建议。",
        f"「满 {C.LEAST_CARS} 辆才说」这个简单办法开口多一倍，也及格，但是压着线：{b['wrong_share']:.2%}。换 40 组随机数重抽，"
        f"它有 {ind[f'满 {C.LEAST_CARS} 辆才说']['over_5_percent']} 组超过 5%，按周期算 {ind['按周期算']['over_5_percent']} 组。",
        f"{q['n']} 道没见过的中文题：关键词规则对 {q['rules']['right']} 道，大模型加程序核对 {q['model_checked']['right']} 道。大模型没有赢。",
        f"{n['n']} 个故意改错的数字全部拦下。不过核对程序只认固定说法，换个平常的说法，对的句子也会被拦。",
        f"只看车推算绿灯几点亮，和官方记录平均差 {r['green_start']['mean_abs_s']} 秒。"]


def main():
    cities = [city_block('lankershim', 'lankershim_')]
    cities.append(city_block('peachtree', 'exam_peachtree_'))
    qa = read(RESULTS / 'qa_examples.json') + sealed_examples()
    data = {'cities': cities, 'qa': qa, 'exam': exam_lines(),
            'lead': '地图软件只看得到一部分开着导航的车。这个工具回答一个问题：看到多少辆车，才敢说某个方向绿灯不够？车不够的时候，它直接说「车太少，先别动」。规则在洛杉矶定，在亚特兰大考过一次，成绩在下面「考得怎么样」。',
            'limits': ['真的绿灯不够的方向，两座城市加起来只见过 1 个（洛杉矶环球影城路南向左转）。「绿灯不够」这句话还不能说已经验证。',
                       '数据是 2005 年洛杉矶和 2006 年亚特兰大两条路，每处只有 15 到 32 分钟的录像，不是中国的路口，也不是今天的车流。',
                       '「标准答案」是同一套规则用全部车辆算出来的，不是工程师现场判断。',
                       '只看有没有放完，不知道没放完是不是因为前面的路堵住了。',
                       '只写「可考虑加几秒」。加多少、从哪里挪、加了有没有用，都没有验证过。']}
    blob = json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
    html = (ROOT / 'web' / 'template.html').read_text(encoding='utf-8').replace('/*DATA*/', blob)
    (ROOT / 'index.html').write_text(html, encoding='utf-8', newline='\n')
    (ROOT / '.nojekyll').write_text('', encoding='utf-8')
    print('index.html', len(html) // 1024, 'KB')


if __name__ == '__main__':
    main()
