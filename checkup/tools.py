"""三个工具：查路口、看原因、写体检单。数字全部来自卡片，工具自己不编。"""
import json
from pathlib import Path

from . import config as C
from . import words
from .cards import rank_key

ROOT = Path(__file__).resolve().parents[1]
NAMES = {'check_junction': '查路口', 'explain_reason': '看原因', 'write_checkup': '写体检单'}
_cards = None


def all_cards():
    """读所有已经算好的卡片。洛杉矶一直有；亚特兰大要等考试跑完才有。"""
    global _cards
    if _cards is None:
        _cards = []
        for city in C.CITIES:
            f = ROOT / 'results' / f'cards_{city}.json'
            if f.exists():
                _cards += json.loads(f.read_text(encoding='utf-8'))
    return _cards


def catalog():
    return {jid: {'name': j['name'], 'en': j['en'], 'city': c['name'],
                  'periods': {k: v['name'] for k, v in c['periods'].items()}}
            for c in C.CITIES.values() for jid, j in c['junctions'].items()}


def _find(junction, period, direction=None, share=0.2):
    cat = catalog()
    if junction not in cat:
        return {'error': f'没有这个路口。有的是：{"、".join(cat)}'}, []
    if period not in cat[junction]['periods']:
        return {'error': f'这个路口没有这个时段。有的是：{"、".join(cat[junction]["periods"])}'}, []
    if direction not in (None, 'NB', 'SB', 'EB', 'WB'):
        return {'error': '方向只能是 NB、SB、EB、WB'}, []
    got = [c for c in all_cards() if c['junction'] == junction and c['period'] == period
           and abs(c['share'] - share) < 1e-9 and (direction is None or c['direction'] == direction)]
    if not got:
        return {'error': '这个路口的结果还没有算出来，或者没有这个导航车比例（可用 0.02、0.05、0.1、0.2、0.3、1）'}, []
    return None, sorted(got, key=rank_key)


def _row(c):
    keep = ('direction', 'move', 'verdict', 'K', 'n', 'm_fail', 'm_slack', 'n_cars', 'wait')
    return {**{k: c[k] for k in keep if k in c}, 'verdict_cn': words.verdict_word(c), 'advice': words.advice(c)}


def check_junction(junction, period, direction=None, share=0.2):
    """查路口：一个路口一个时段各方向的结论，最该看的排前面。"""
    err, got = _find(junction, period, direction, share)
    if err:
        return err
    return {'tool': 'check_junction', 'junction': junction, 'period': period, 'share': share,
            'rows': [_row(c) for c in got], 'text': words.template(got[0])}


def explain_reason(junction, period, direction=None, share=0.2):
    """看原因：一个方向为什么是这个结论，逐个周期列出看到了什么。没说方向就讲排在最前面的那个。"""
    err, got = _find(junction, period, direction, share)
    if err:
        return err
    c = got[0]
    sign = {'fail': '有车一轮没过去', 'slack': '看起来有富余', 'seen': '有车过去了，看不出松紧', 'none': '没有看到导航车'}
    return {'tool': 'explain_reason', 'junction': junction, 'period': period, 'share': share, **_row(c),
            'facts': words.phrases(c), 'cycles': [{'cycle': x['cycle'] + 1, 'green_s': x['green_s'],
                                                   'seen': sign[x['sign']]} for x in c.get('cycles', [])],
            'text': words.template(c)}


def write_checkup(junction, period, direction=None, share=0.2):
    """写体检单：一张表，留出「采纳、退回、拿不准」给工程师填。"""
    err, got = _find(junction, period, direction, share)
    if err:
        return err
    name, pname = words.place(got[0])
    lines = [f'# {name}路口体检单', '', f'时段：{pname}。假设 {share:.0%} 的车开着导航。', '',
             '| 方向 | 结论 | 依据 | 建议 | 工程师意见（采纳、退回、拿不准） |', '|---|---|---|---|---|']
    for c in got:
        way = f"{words.WAY[c['direction']]}{C.MOVE_CN[c['move']]}"
        lines.append(f"| {way} | {words.verdict_word(c)} | {'，'.join(words.phrases(c)) or '无'} | {words.advice(c)} | |")
    lines += ['', '只说明这一天这一段时间。加多少秒、从哪里挪，由工程师定。']
    return {'tool': 'write_checkup', 'junction': junction, 'period': period, 'share': share,
            'rows': [_row(c) for c in got], 'text': '\n'.join(lines)}


TOOLS = {'check_junction': check_junction, 'explain_reason': explain_reason, 'write_checkup': write_checkup}
