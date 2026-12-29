"""第 6 步：把结果装进一个网页文件 index.html。双击能打开，不联网也能用。"""
import json

from common import RESULTS, ROOT, read
from checkup import config as C
from checkup import words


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
                     'wrong_share': '没开过口' if a['wrong_share'] is None else f"{a['wrong_share']:.1%}"})
    n = len(units)
    note = (f"{info['name']}，{n} 个能判断的方向和时段，五档比例各抽 {C.DRAWS} 次，每个方向每次算一条。"
            '「谁停得最久就给谁」每个路口每次只说一句，所以总数不同。同一批车反复抽，这些次数不能当成互相独立的证据。')
    order = {u: i for i, u in enumerate(sorted({c['id'] for c in cards}))}
    from checkup.cards import rank_key
    cards.sort(key=lambda c: (c['share'], rank_key(c), order[c['id']]))
    return {'id': cid, 'name': info['name'], 'junctions': {k: {'name': j['name'], 'en': j['en']} for k, j in info['junctions'].items()},
            'periods': {k: p['name'] for k, p in info['periods'].items()}, 'cards': cards, 'truth': truth,
            'methods': {'rows': rows, 'note': note}}


def main():
    cities = [city_block('lankershim', 'lankershim_')]
    if (RESULTS / 'cards_peachtree.json').exists():
        cities.append(city_block('peachtree', 'exam_peachtree_'))
    qa = read(RESULTS / 'qa_examples.json') if (RESULTS / 'qa_examples.json').exists() else []
    data = {'cities': cities, 'qa': qa,
            'lead': '地图软件只看得到一部分开着导航的车。这个工具回答一个问题：看到多少辆车，才敢说某个方向绿灯不够？车不够的时候，它直接说「车太少，先别动」。',
            'limits': ['数据是 2005 年洛杉矶一条路上半小时的录像，不是中国的路口，也不是今天的车流。',
                       '「标准答案」是同一套规则用全部车辆算出来的，不是工程师现场判断。',
                       '只看有没有放完，不知道没放完是不是因为前面的路堵住了。',
                       '只写「可考虑加几秒」。加多少、从哪里挪、加了有没有用，都没有验证过。']}
    if len(cities) > 1:
        data['limits'][0] = '数据是 2005 年洛杉矶和 2006 年亚特兰大两条路，每处只有 15 到 32 分钟的录像，不是中国的路口，也不是今天的车流。'
    blob = json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
    html = (ROOT / 'web' / 'template.html').read_text(encoding='utf-8').replace('/*DATA*/', blob)
    (ROOT / 'index.html').write_text(html, encoding='utf-8', newline='\n')
    (ROOT / '.nojekyll').write_text('', encoding='utf-8')
    print('index.html', len(html) // 1024, 'KB')


if __name__ == '__main__':
    main()
