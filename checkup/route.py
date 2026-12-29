"""把一句中文问题变成：用哪个工具、哪个路口、哪个时段、哪个方向；或者反问；或者说明不做。

两种办法：
  rules  关键词规则，不用大模型
  model  本机大模型填表，再由程序核对（路口必须真的在问题里出现过）
最后「回答、反问、不做」由同一段代码决定。

标着「考后补」的几处，是看过封存的 40 道题以后才加的，不算进考试成绩（见 docs/exam.md）。
"""
import re

from . import config as C

CN = {'十': 10, '十一': 11, '十二': 12, '十三': 13, '十四': 14, '十五': 15, '十六': 16}


def _norm(q):
    t = q.lower().replace('：', ':').replace('－', '-').replace('　', ' ')
    return t.translate(str.maketrans('０１２３４５６７８９', '0123456789'))


# ---------- 从文字里找路口、时段、方向 ----------

ALIAS = {
    'L1': r'101|公路出口|高速出口|匝道|下高速|off-?ramp|(?<![a-z])l1(?!\d)',
    'L2': r'环球影城|环球(?!.{0,2}冲击)|universal|cahuenga|卡文格|(?<![a-z])l2(?!\d)',
    'L3': r'主街|缅因街|main\s*st|(?<![a-z])l3(?!\d)',
    'L4': r'斯图尔特|斯图亚特|stewart|valleyheart|(?<![a-z])l4(?!\d)',
}
NUM_ST = {10: 'P10', 11: 'P11', 12: 'P12', 14: 'P14'}


# 考后补：别的城市也有 14 街。名单不全，只列常见的大城市
ELSEWHERE = (r'纽约|芝加哥|旧金山|波士顿|西雅图|伦敦|巴黎|东京|新加坡|香港|北京|上海|广州|深圳|杭州|南京|苏州|武汉|成都|重庆|'
             r'西安|天津|长沙|郑州|青岛|new york|chicago|london|singapore')
FIXED = r'打错|说错|写错|搞错|弄错|更正|应该是|不对[，,是]'


def find_junction(q):
    """返回（编号，还是 None，还是 'unknown'）。unknown＝提到了一个数据里没有的路口。"""
    t = _norm(q)
    if re.search(ELSEWHERE, t):
        return 'unknown'
    hits = street_hits(t)
    if hits:
        return (max(hits) if re.search(FIXED, t) else min(hits))[1]      # 自己改过口的，听后说的那个
    if re.search(r'tenth', t):
        return 'P10'
    if re.search(r'eleventh', t):
        return 'P11'
    if re.search(r'twelfth', t):
        return 'P12'
    if re.search(r'fourteenth', t):
        return 'P14'
    return None


def street_hits(t):
    """原话里提到的每个路口：（位置，编号）。"""
    hits = []
    for m in re.finditer(r'(?:第\s*)?(\d{1,3}|十[一二三四五六七八九]?)\s*(?:号\s*)?(?:大?街|th(?![a-z])|st\s+st|路口)', t):
        x = m.group(1)
        n = int(x) if x.isdigit() else CN.get(x, -1)
        if n == 101:
            continue
        hits.append((m.start(), NUM_ST.get(n, 'unknown')))
    for j, p in ALIAS.items():
        m = re.search(p, t)
        if m:
            hits.append((m.start(), j))
    m = re.search(r'(?<![a-z])p(1[0-4])(?!\d)', t)
    if m:
        hits.append((m.start(), NUM_ST.get(int(m.group(1)), 'unknown')))
    return hits


def more_than_one(q):
    """考后补：一句话里问了两个路口或两个时段。这时先反问，不挑一个硬答。"""
    t = _norm(q)
    if re.search(FIXED, t):
        return False
    if len({j for _, j in street_hits(t)}) > 1:
        return True
    noon, late = re.search(r'中午|午间|正午|(?<!\d)12:(4[5-9]|5\d)', t), re.search(r'下午|傍晚|晚高峰|(?<!\d)16:0\d', t)
    return bool(noon and late)


HOUR_CN = {'一': 1, '二': 2, '两': 2, '三': 3, '四': 4, '五': 5, '六': 6, '七': 7, '八': 8, '九': 9, '十': 10,
           '十一': 11, '十二': 12}


def find_clock(q):
    """把问题里的钟点变成一天里的第几分钟，没有就是 None。"""
    t = _norm(q)
    pm = bool(re.search(r'下午|傍晚|晚上|晚高峰|夜里|今晚', t))
    m = re.search(r'(\d{1,2}):(\d{2})', t)
    if m:
        h, mi = int(m.group(1)), int(m.group(2))
    else:
        m = re.search(r'(\d{1,2}|十[一二]?|[一二两三四五六七八九])\s*点(?:钟)?\s*(半|一刻|三刻|\d{1,2}|[二三四五]十[五]?)?', t)
        if not m:
            return None
        x = m.group(1)
        h = int(x) if x.isdigit() else HOUR_CN[x]
        r = m.group(2)
        mi = {'半': 30, '一刻': 15, '三刻': 45, None: 0}.get(r)
        if mi is None:
            mi = int(r) if r.isdigit() else HOUR_CN[r[0]] * 10 + (5 if len(r) == 3 else 0)
    if pm and h < 12:
        h += 12
    if h in (1, 2, 3, 4, 5) and not re.search(r'凌晨|早上|清晨', t) and not pm:
        h += 12                                       # 光说「四点」按下午算
    return h * 60 + mi


SPANS = {'L-0828': (8 * 60 + 28, 8 * 60 + 45), 'L-0845': (8 * 60 + 45, 9 * 60),
         'P-1245': (12 * 60 + 45, 13 * 60), 'P-1600': (16 * 60, 16 * 60 + 15)}


def find_period(q, city):
    """返回时段编号；没说是 None；说了但没有数据是 'unknown'。"""
    t = _norm(q)
    mine = [p for p in SPANS if p.startswith('L' if city == 'lankershim' else 'P')] if city else list(SPANS)
    for p in SPANS:
        if p.lower() in t:
            return p if p in mine else 'unknown'
    c = find_clock(q)
    if c is not None:
        got = [p for p in mine if SPANS[p][0] <= c < SPANS[p][1]]
        if not got:                                   # 说整点的，容许差一刻钟以内
            got = [p for p in mine if SPANS[p][0] - 15 <= c <= SPANS[p][1]]
        return got[0] if got else 'unknown'
    if city != 'lankershim':
        if re.search(r'中午|午间|正午|午饭|(?<!after)noon', t):
            return 'P-1245'
        if re.search(r'下午|午后|傍晚|晚高峰|afternoon', t):
            return 'P-1600'
    if city == 'lankershim':
        if re.search(r'前半段|前一段|前面那段|头一段|第一段|第一个时段', t):
            return 'L-0828'
        if re.search(r'后半段|后一段|后面那段|第二段|第二个时段', t):
            return 'L-0845'
        if re.search(r'中午|下午|晚上|夜里|凌晨|傍晚', t):
            return 'unknown'
    if re.search(r'晚上|夜里|凌晨|半夜|午夜', t) or (city == 'peachtree' and re.search(r'早上|早晨|早高峰|清晨|上午', t)):
        return 'unknown'
    return None


WAYS = [('NB', r'北向|往北|向北|朝北|由南向北|从南往北|从南向北|南往北|南进口|南口|northbound|北上|\bnb\b'),
        ('SB', r'南向|往南|向南|朝南|由北向南|从北往南|从北向南|北往南|北进口|北口|southbound|南下|\bsb\b'),
        ('EB', r'东向|往东|向东|朝东|由西向东|从西往东|从西向东|西往东|西进口|西口|eastbound|\beb\b'),
        ('WB', r'西向|往西|向西|朝西|由东向西|从东往西|从东向西|东往西|东进口|东口|westbound|\bwb\b')]


def find_direction(q):
    t = _norm(q)
    # 「由南向北」里同时含「南向」，先认长的
    for d, p in (('NB', r'(由|从)?南(向|往|朝|到)北'), ('SB', r'(由|从)?北(向|往|朝|到)南'),
                 ('EB', r'(由|从)?西(向|往|朝|到)东'), ('WB', r'(由|从)?东(向|往|朝|到)西')):
        if re.search(p, t):
            return d
    hits = [(m.start(), d) for d, p in WAYS for m in [re.search(p, t)] if m]
    return min(hits)[1] if hits else None


OTHER = (r'省(下)?(多少|几)|节省|能省|少(等|堵)(多少|几)|快(多少|几)|缩短|提升|提高.{0,4}(效率|速度)|仿真|模拟|放行顺序|相序|相位(顺序|调整|改)|'
         r'(帮我|直接|马上|立刻|替我|自动).{0,16}(改|调|下发|延长|加)|下发|改成|调成|天气|停车(?=场|位|费)|(?:哪|能|好|可以).{0,4}停车|多过(多少|几)|发到|限速|事故|罚款|违章|'
         r'效率|对调|调换|换个顺序|先放(左转|直行)|把.{0,16}(绿灯|红灯|配时).{0,4}(改|调|延长|加|设)|关掉|远程|'
         r'导航到|怎么走|路线|公交|地铁|股票|笑话|写首|翻译|预测|明天|下周|装.{0,4}(红绿灯|摄像头)|抓拍')
WHY = r'为什么|为什吗|为啥|为何|(?:怎么|咋)(?:这么|那么|老是|总是)|原因|依据|凭什么|怎么(看出|得出|判断|想|定|算)|理由|根据什么|证据|咋(看出|得出)|解释|根据|怎么来|看出来|支撑|靠不靠谱'
SHEET = r'体检|体简单|报告|清单|单子|表格|一张表|汇总|(写|出|来|开|做|给我|弄)(一)?(个|份|张)|导出|打印|生成|整理|一页纸|弄成'


def find_intent(q):
    t = _norm(q)
    if re.search(OTHER, t):
        return 'other'
    if re.search(SHEET, t):
        return 'sheet'
    if re.search(WHY, t):
        return 'why'
    return 'check'


TOOL = {'check': 'check_junction', 'why': 'explain_reason', 'sheet': 'write_checkup'}


def city_of(j):
    return next((c for c, v in C.CITIES.items() if j in v['junctions']), None)


def settle(intent, junction, period, direction):
    """同一段代码决定：回答、反问、还是不做。"""
    out = {'tool': TOOL.get(intent), 'junction': junction, 'period': period, 'direction': direction}
    if intent == 'other':
        return {'tool': None, 'junction': None, 'period': None, 'direction': None, 'action': 'decline',
                'say': '这个工具只看绿灯够不够，不估算能省多少时间，不改放行顺序，也不会改动信号灯。'}
    if junction == 'unknown' or period == 'unknown' or (
            junction and period and period not in C.CITIES[city_of(junction)]['periods']):
        return {**out, 'junction': None if junction == 'unknown' else junction,
                'period': None if period == 'unknown' else period, 'action': 'decline',
                'say': '没有这个路口或这个时段的数据。'}
    lack = [n for n, v in (('哪个路口', junction), ('哪个时段', period)) if not v]
    if lack:
        return {**out, 'action': 'ask', 'say': f'请问是{"、".join(lack)}？'}
    return {**out, 'action': 'answer', 'say': ''}


TWO = {'tool': None, 'junction': None, 'period': None, 'direction': None, 'action': 'ask',
       'say': '一次只能查一个路口、一个时段。请问先看哪个路口、哪个时段？'}


def by_rules(q):
    if find_intent(q) != 'other' and more_than_one(q):
        return dict(TWO)
    j = find_junction(q)
    p = find_period(q, city_of(j) if j not in (None, 'unknown') else None)
    return settle(find_intent(q), j, p, find_direction(q))


# ---------- 大模型填表 ----------

def _menu():
    lines = []
    for c in C.CITIES.values():
        lines.append(f"{c['name']}：")
        lines += [f"  路口 {j}：{v['name']}（{v['en']}）" for j, v in c['junctions'].items()]
        lines += [f"  时段 {p}：{v['name']}" for p, v in c['periods'].items()]
    return '\n'.join(lines)


PROMPT = f"""你把信号工程师的一句话填成表格，只填表，不回答问题。

能查的数据：
{_menu()}

表格四项：
intent 想做什么：
  check  问路口现在怎么样：绿灯够不够、短不短、浪费不浪费、堵不堵、车过不过得完、哪个方向该看
  why    已经有了结论，问为什么、依据是什么、怎么看出来的
  sheet  要一份体检单、报告、表格、一页纸
  other  这个工具不做的事：问加灯以后能省多少时间或多过几辆车，要改放行顺序，要直接改灯或下发，问天气、停车、路线
  只是在打听路口情况的，说得再随便也是 check，不是 other。
junction 路口编号。没提到路口填 none；提到了具体路名但上面没有填 unknown（例如第 13 街、建设路）。
period 时段编号。没提到时间填 none；提到了但上面没有填 unknown（例如晚上九点）。
  「中午」是 P-1245，「下午」或「四点」是 P-1600，「八点半」是 L-0828，「八点五十」是 L-0845。
direction 车往哪边开：NB 往北，SB 往南，EB 往东，WB 往西。没提到填 none。
  「南进口」的车往北开，填 NB；「北进口」的车往南开，填 SB。

例子：
「10 街中午往北绿灯够吗」 -> check, P10, P-1245, NB
「斯图尔特街八点半往南那边是不是老堵着」 -> check, L4, L-0828, SB
「北向绿灯是不是给长了」 -> check, none, none, NB
「凭什么说主街八点五十南向有空」 -> why, L3, L-0845, SB
「给我出一张体检单」 -> sheet, none, none, none
「14 街下午加五秒能少等多久」 -> other, P14, P-1600, none
「12 街中午先放直行行不行」 -> other, P12, P-1245, none

这句话是："""

SCHEMA = {'type': 'object', 'properties': {
    'intent': {'type': 'string', 'enum': ['check', 'why', 'sheet', 'other']},
    'junction': {'type': 'string', 'enum': [j for c in C.CITIES.values() for j in c['junctions']] + ['none', 'unknown']},
    'period': {'type': 'string', 'enum': [p for c in C.CITIES.values() for p in c['periods']] + ['none', 'unknown']},
    'direction': {'type': 'string', 'enum': ['NB', 'SB', 'EB', 'WB', 'none']}},
    'required': ['intent', 'junction', 'period', 'direction']}


def _none(x):
    return None if x == 'none' else x


def by_model(q, call):
    """call(prompt, schema) -> dict。返回（只用模型的结果，模型加程序核对的结果，模型填的表）。"""
    raw = call(PROMPT + q.strip() + '\n', SCHEMA)
    j, p, d = _none(raw['junction']), _none(raw['period']), _none(raw['direction'])
    plain = settle(raw['intent'], j, p, d)
    return plain, checked(q, raw), raw


def checked(q, raw):
    """程序核对：模型填的路口、时段，要在原话里找得到影子；找不到就当没说。"""
    if find_intent(q) == 'other':
        return settle('other', None, None, None)       # 考后补：原话里明明在问预测、改灯，模型没听出来
    if raw['intent'] != 'other' and more_than_one(q):
        return dict(TWO)
    j, p, d = _none(raw['junction']), _none(raw['period']), _none(raw['direction'])
    seen = find_junction(q)
    if seen == 'unknown':
        j = 'unknown'                                  # 考后补：说的是别的城市
    if j not in (None, 'unknown') and seen is None and not _latin(q):
        j = None                                       # 原话没提路口，模型自己补的
    if seen not in (None, 'unknown') and j != seen:
        j = seen
    city = city_of(j) if j not in (None, 'unknown') else None
    seen_p = find_period(q, city)
    if p not in (None, 'unknown') and seen_p is None:
        p = None                                       # 原话没提时间
    if seen_p is not None and p != seen_p:
        p = seen_p
    seen_d = find_direction(q)
    if seen_d is not None:
        d = seen_d
    elif d is not None and not re.search('[东南西北]|bound', _norm(q)):
        d = None
    return settle(raw['intent'], j, p, d)


def _latin(q):
    """原话里有英文路名。方向和时间的英文词不算。"""
    t = re.sub(r'(north|south|east|west)bound|(after)?noon|peachtree|lankershim|street|junction', '', q.lower())
    return bool(re.search(r'[a-z]{4,}', t))
