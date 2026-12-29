"""所有界线和路口资料都放在这里。冻结之后不许再改。"""

# ---- 标准答案用的界线（见 docs/design.md）----
STOP_SPEED = 5.0          # 英尺/秒，低于它算停下（约每小时 5 公里）
FREE_SPEED = 10.0         # 英尺/秒，全程不低于它算「几乎不减速」
JOIN_BEFORE_END = 10.0    # 秒，绿灯结束前至少这么早就停下排队，才算「这一轮没放完」
AFTER_YELLOW = 2.0        # 秒，黄灯结束后再给 2 秒过线
SLACK = 15.0              # 秒，绿灯结束前至少富余这么久才算「有富余」
SHORT_SHARE = 1 / 3       # 没放完的周期占这么多以上：绿灯不够
SPARE_SHARE = 2 / 3       # 有富余的周期占这么多以上：绿灯有空
SPARE_MAX_FAIL = 1        # 说「有空」时最多允许几个周期没放完
MIN_VISIBLE_FT = 200.0    # 停车线前至少能看到这么长，才看得到排队
MIN_CARS_ALL = 10         # 全部车辆不到这么多的方向不参加考核

# ---- 工具用的界线（由 scripts/choose_rule.py 在洛杉矶选出，写回这里）----
ALPHA = 0.02              # 「碰巧摸到这么多」的概率不超过它才开口
LEAST_CARS = 15            # 对照办法「满 N 辆才说」的 N

# ---- 抽样 ----
RATES = (0.02, 0.05, 0.10, 0.20, 0.30)
DRAWS = 200
SEED = 20261229
PASS_LINE = 0.05          # 说错除以开口，及格线

VERDICT = {
    'short': '绿灯不够',
    'spare': '绿灯有空',
    'unsure': '说不准',
    'few': '车太少，先别动',
    'blind': '看不到排队，不判断',
}
DIR_CN = {'NB': '北向', 'SB': '南向', 'EB': '东向', 'WB': '西向'}
MOVE_CN = {'T': '直行', 'L': '左转'}

# 每个路口：编号、名字、文件里的 Int_ID、进来的路段（方向 -> Section_ID）
CITIES = {
    'lankershim': {
        'name': '洛杉矶 Lankershim 大道',
        'date': '2005-06-16',
        'junctions': {
            'L1': {'name': '101 公路出口', 'en': 'US-101 off-ramp', 'int_id': 1,
                   'section': {'NB': 1, 'SB': 2}, 'report': 87},
            'L2': {'name': '环球影城路', 'en': 'Universal Hollywood Dr', 'int_id': 2,
                   'section': {'NB': 2, 'SB': 3}, 'report': 88},
            'L3': {'name': '主街', 'en': 'Main St', 'int_id': 3,
                   'section': {'NB': 3, 'SB': 4}, 'report': 89},
            'L4': {'name': '詹姆斯斯图尔特街', 'en': 'James Stewart Ave', 'int_id': 4,
                   'section': {'NB': 4, 'SB': 5}, 'report': 90},
        },
        'periods': {
            'L-0828': {'name': '08:28 到 08:45', 'start': 0.0, 'end': 1020.0, 'clock0': '08:28'},
            'L-0845': {'name': '08:45 到 09:00', 'start': 1020.0, 'end': 1920.0, 'clock0': '08:28'},
        },
    },
    'peachtree': {
        'name': '亚特兰大 Peachtree 街',
        'date': '2006-11-08',
        'junctions': {
            'P10': {'name': '第 10 街', 'en': '10th St', 'int_id': 1,
                    'section': {'NB': 1, 'SB': 2}, 'report': '10th'},
            'P11': {'name': '第 11 街', 'en': '11th St', 'int_id': 2,
                    'section': {'NB': 2, 'SB': 3}, 'report': '11th'},
            'P12': {'name': '第 12 街', 'en': '12th St', 'int_id': 3,
                    'section': {'NB': 3, 'SB': 4}, 'report': '12th'},
            'P14': {'name': '第 14 街', 'en': '14th St', 'int_id': 5,
                    'section': {'NB': 5, 'SB': 6}, 'report': '14th'},
        },
        'periods': {
            'P-1245': {'name': '12:45 到 13:00', 'start': 0.0, 'end': 900.0, 'clock0': '12:45',
                       'base': 1163018600, 'file': '1245-0100'},
            'P-1600': {'name': '16:00 到 16:15', 'start': 0.0, 'end': 900.0, 'clock0': '16:00',
                       'base': 1163030300, 'file': '0400-0415'},
        },
    },
}
