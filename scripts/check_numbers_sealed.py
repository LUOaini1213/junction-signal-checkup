"""封存的 20 种「改错一个数」的做法，用在亚特兰大的真实结果上，看核对程序拦不拦得住。考官写的，结果存进 results/exam_numbers.json。

做法见 data/questions/sealed_altered_numbers.jsonl。写做法的 AI 助手没看过这个工具，有 8 种要用的数工具不报，
就换成工具有的数，改法不变，每一条都写在 note 里。每种做法用两种说法各试一次：
  plain  平常的说法，例如「平均每辆停 24 秒」
  tool   工具自己的固定说法，例如「平均停了 24 秒」
两种说法都把没改错的句子也交上去，免得一个「什么都拦」的程序拿满分。
"""
from common import RESULTS, save
from checkup import tools, words
from checkup.cards import rank_key

CARDS = [c for c in tools.all_cards() if c['junction'].startswith('P') and c['share'] == 0.2]
WAY = {'NB': '往北', 'SB': '往南', 'EB': '往东', 'WB': '往西'}
TIME = {'P-1245': '中午', 'P-1600': '下午四点'}
HAN = '零一二三四五六七八九十'
SAID = {'停车秒': '平均停了 {} 秒', '周期数': '一共 {} 个周期', '车数': '看到了 {} 辆导航车'}
STOP, CARS = '的车，平均每辆停{}秒。', '一共数到{}辆车。'


def card(junction, period, direction):
    """这个方向没有数据，就按往北、往南、往东、往西的顺序换第一个有的。"""
    for d in (direction, 'NB', 'SB', 'EB', 'WB'):
        got = sorted((c for c in CARDS if (c['junction'], c['period'], c['direction']) == (junction, period, d) and 'K' in c), key=rank_key)
        if got:
            return got[0], '' if d == direction else f'{WAY[direction]}没有数据，换成{WAY[d]}'
    raise KeyError(junction)


def swap(v):
    """最前面两位对调；只有一位或两位一样时加 9。"""
    t = str(v)
    return int(t[1] + t[0] + t[2:]) if len(t) > 1 and t[0] != t[1] else v + 9


def wide(v):
    return str(v).translate(str.maketrans('0123456789', '０１２３４５６７８９'))


def nudge(v):
    return v + 2 if v % 10 < 8 else v - 2


# 编号，路口、时段、方向，改哪个数，怎么改（卡片，原数）-> 新数，平常的说法，说明
RECIPES = [
    ('N01', 'P10', 'P-1245', 'NB', '停车秒', lambda c, v: v + 1, STOP, ''),
    ('N02', 'P14', 'P-1600', 'SB', '车数', lambda c, v: c['n'], '一共看到{}辆车。', '工具不报放走和剩下；改用车数，换成同一句里的「覆盖几个周期」'),
    ('N03', 'P11', 'P-1600', 'NB', '车数', lambda c, v: v + 1, CARS, '工具不报剩下；改用车数'),
    ('N04', 'P12', 'P-1245', 'SB', '停车秒', lambda c, v: v / 10 if v else 5, STOP, ''),
    ('N05', 'P10', 'P-1600', 'WB', '停车秒', lambda c, v: swap(v), STOP, ''),
    ('N06', 'P14', 'P-1245', 'EB', '车数', lambda c, v: v + 2, CARS, '工具不报剩下，这个路口也没有别的方向可换；改用车数加 2'),
    ('N07', 'P11', 'P-1245', 'SB', '停车秒', lambda c, v: card('P11', 'P-1600', 'SB')[0]['wait'], STOP, ''),
    ('N08', 'P12', 'P-1600', 'NB', '车数', lambda c, v: card('P14', 'P-1600', 'NB')[0]['n_cars'], CARS, '工具不报放走，第 10 街往北没有数据；改用第 14 街的车数'),
    ('N09', 'P10', 'P-1245', 'SB', '车数', lambda c, v: v + 1, CARS, '没放完的是 0 个，工具不写 0；改用车数加 1'),
    ('N10', 'P14', 'P-1600', 'NB', '周期数', lambda c, v: v - 1, '这一刻钟一共{}个周期。', ''),
    ('N11', 'P11', 'P-1600', 'SB', '停车秒', lambda c, v: v + 10, STOP, '工具不报占比；按写好的办法改用停车秒加 10'),
    ('N12', 'P12', 'P-1245', 'NB', '停车秒', lambda c, v: int(f'{v}0') if v else 10, STOP, '原数是整数，按写好的办法在末尾补 0'),
    ('N13', 'P10', 'P-1600', 'NB', '周期数', lambda c, v: HAN[v + 1], '一共{}个周期。', '没放完的是 0 个；按写好的办法改用周期数，写成汉字再加 1'),
    ('N14', 'P14', 'P-1245', 'SB', '车数', lambda c, v: wide(nudge(v)), '一共看到了{}辆车。', ''),
    ('N15', 'P11', 'P-1245', 'NB', '路口', None, '', '只把第 11 街改成第 12 街'),
    ('N16', 'P12', 'P-1600', 'SB', '时刻', None, '', '只把 16:00 改成 16:30'),
    ('N17', 'P10', 'P-1245', 'NB', '车数', lambda c, v: v - 2 if v % 10 >= 2 else v + 2, CARS, ''),
    ('N18', 'P14', 'P-1600', 'SB', '停车秒', lambda c, v: v + 10, STOP, '工具从来不说加几秒，也不报平均绿灯；改用停车秒加 10'),
    ('N19', 'P11', 'P-1600', 'NB', '停车秒', lambda c, v: v + 2, '的车，平均每辆大约停{}秒。', ''),
    ('N20', 'P12', 'P-1245', 'NB', '车数', lambda c, v: v + 3, '的车，15分钟一共看到{}辆。', '')]


def build(name, junction, period, direction, slot, change, plain, note):
    c, moved = card(junction, period, direction)
    spot, when = words.where(c)
    good = f"{spot}，{when}，结论：{words.verdict_word(c)}。{'，'.join(words.phrases(c))}。建议：{words.advice(c)}。"
    street, way = f"{junction[1:]}街", WAY[c['direction']]
    if slot == '路口':
        old, new = '11', '12'
        said = f"街中午{way}的车，平均每辆停{c['wait']}秒。"
        ok, bad, tool_bad = '11' + said, '12' + said, good.replace('第 11 街', '第 12 街')
    elif slot == '时刻':
        old, new = '16:00', '16:30'
        ok = f"12街16:00这一刻钟，{way}平均每辆停{c['wait']}秒。"
        bad, tool_bad = ok.replace(old, new), good.replace(old, new)
    else:
        old = {'停车秒': c['wait'], '周期数': c['K'], '车数': c['n_cars']}[slot]
        new = change(c, old)
        if new == old:
            new = old + 2
        shown = {'N13': HAN[old] if old < 11 else old, 'N14': wide(old)}.get(name, old)
        ok, bad = (street + TIME[period] + way + plain.format(x) for x in (shown, new))
        tool_bad = good.replace(SAID[slot].format(old), SAID[slot].format(new))
    assert ok != bad and good != tool_bad, name
    row = {'id': name, 'unit': c['id'], 'slot': slot, 'old': str(old), 'new': str(new), 'note': '；'.join(x for x in (moved, note) if x)}
    for k, text in (('plain_ok', ok), ('plain_bad', bad), ('tool_ok', good), ('tool_bad', tool_bad)):
        row[k] = {'text': text, 'problems': words.check(text, c)}
    return row


def main():
    rows = [build(*r) for r in RECIPES]

    def passed(k):
        return sum(not r[k]['problems'] for r in rows)
    out = {'n': len(rows), 'plain_wording': {'changed_blocked': len(rows) - passed('plain_bad'), 'correct_passed': passed('plain_ok')},
           'tool_wording': {'changed_blocked': len(rows) - passed('tool_bad'), 'correct_passed': passed('tool_ok')}, 'rows': rows}
    save(RESULTS / 'exam_numbers.json', out)
    print({k: v for k, v in out.items() if k != 'rows'})


if __name__ == '__main__':
    main()
