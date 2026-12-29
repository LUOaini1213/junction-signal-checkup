"""说明文字：事实短语、固定模板、逐个核对数字。

核对办法：每个数字都必须和它的说法连在一起，一个字不差地出现，例如「3 个周期有车一轮没过去」。
把这些短语从文字里划掉以后，剩下的文字里不许再有任何数字。
所以把 3 改成 5、把两个数字对调、多写一个数字，都会露出来。
"""
import re

from . import config as C

WAY = {'NB': '北向', 'SB': '南向', 'EB': '东向', 'WB': '西向'}
NEVER = ('保证', '一定能', '节省', '省下', '缩短', '提升', '提高', '效率', '改放行', '放行顺序', '仿真', '预计')


def where(card):
    j, p = place(card)
    return f"{j}路口{WAY[card['direction']]}{C.MOVE_CN[card['move']]}", p


def place(card):
    for city in C.CITIES.values():
        if card['junction'] in city['junctions']:
            return city['junctions'][card['junction']]['name'], city['periods'][card['period']]['name']
    raise KeyError(card['junction'])


def phrases(card):
    """这张卡片允许出现的数字，连同说法。"""
    if 'K' not in card:
        return []
    out = [f"一共 {card['K']} 个周期"]
    if card['n_cars'] == 0:
        out.append('一辆导航车都没看到')
    else:
        out += [f"看到了 {card['n_cars']} 辆{'导航' if card['share'] < 1 else ''}车", f"覆盖了 {card['n']} 个周期"]
        if card['wait'] is not None:
            out.append(f"平均停了 {card['wait']} 秒")
    if card['m_fail']:
        out.append(f"{card['m_fail']} 个周期有车一轮没过去")
    if card['m_slack']:
        out.append(f"{card['m_slack']} 个周期看起来有富余")
    return out


def advice(card):
    v = card['verdict']
    way = f"{WAY[card['direction']]}{C.MOVE_CN[card['move']]}"
    return {
        'short': f'可考虑给{way}加几秒绿灯，加多少由工程师定',
        'spare': '不用加绿灯',
        'unsure': '先不动，用现场录像或检测器再核对',
        'few': '车太少，先别动',
        'blind': '这个方向拍不到排队，不判断',
        'too_quiet': '这个时段车很少，不判断',
        'no_signal': '没有对应的绿灯记录，不判断',
    }[v]


def verdict_word(card):
    return {'short': '绿灯不够', 'spare': '绿灯有空', 'unsure': '说不准', 'few': '车太少'}.get(card['verdict'], '不判断')


def template(card):
    """固定模板。模型写的说明没通过核对时就用它。"""
    spot, period = where(card)
    if 'K' not in card:
        return f'{spot}，{period}：{advice(card)}。'
    ph = phrases(card)
    head = f'{spot}，{period}，结论：{verdict_word(card)}。'
    if card['n_cars'] == 0:
        return f"{head}这个时段{ph[0]}，{ph[1]}。建议：{advice(card)}。"
    body = f"这个时段{ph[0]}，{ph[1]}，{ph[2]}"
    rest = [x for x in ph[3:] if not x.startswith('平均')]
    if rest:
        body += '；其中有 ' + '，有 '.join(rest)
    return f'{head}{body}。建议：{advice(card)}。'


def with_place(card, text):
    """文字里没写清是哪个方向，就由程序在前面补上。"""
    spot, period = where(card)
    return text if squeeze(spot) in squeeze(text) else f'{spot}，{period}。{text}'


def squeeze(s):
    return re.sub(r'\s+', '', s)


DIGIT = re.compile(r'[0-9０-９①-⑳⑴-⒇ⅠⅡⅢⅣⅤⅥⅦⅧⅨⅩ]')
HAN = '零〇一二两三四五六七八九十百千万半壹贰叁肆伍陆柒捌玖拾'
HAN_NUM = re.compile(f'[{HAN}]+(?:个|辆|秒|分|成|倍|次|趟|车|条|点|街|周期|%|％|□)|□[{HAN}]|百分之|[%％]')


def check(text, card):
    """返回问题清单，空的就是通过。"""
    bad = []
    t = squeeze(text)
    if not t:
        return ['没有内容']
    spot, period = where(card)
    rest = t.replace(squeeze(period), '').replace(squeeze(place(card)[0]), '')
    # 长的短语先划，免得短的把长的切断
    for p in sorted(map(squeeze, phrases(card)), key=len, reverse=True):
        rest = re.sub(f'(?<![0-9０-９{HAN}]){re.escape(p)}', '□', rest)
    if DIGIT.search(rest):
        bad.append('有数字对不上：' + '、'.join(sorted(set(DIGIT.findall(rest)))))
    m = HAN_NUM.search(rest)
    if m:
        bad.append('有中文数字对不上：' + m.group(0))
    want = verdict_word(card)
    if want not in t:
        bad.append('没有写出结论：' + want)
    for w in ('绿灯不够', '绿灯有空', '说不准', '车太少'):
        if w != want and w in t:
            bad.append('写了别的结论：' + w)
    if card['verdict'] != 'short' and re.search('加几秒|增加绿灯|延长绿灯|加绿灯(?!。|，|；|$)', t.replace('不用加绿灯', '')):
        bad.append('没有把握却建议加绿灯')
    for d in WAY.values():
        if d != WAY[card['direction']] and d in t:
            bad.append('方向写错：' + d)
    other = {'T': '左转', 'L': '直行'}[card['move']]
    if other in t:
        bad.append('转向写错：' + other)
    for w in NEVER:
        if w in t:
            bad.append('写了不该写的话：' + w)
    return bad
