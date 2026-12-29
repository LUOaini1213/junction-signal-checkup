"""造一份假的、和亚特兰大同格式的数据，用来彩排考试脚本。车和灯都是编的，答案事先知道。

第 11 街南向直行：每轮绿灯只有 12 秒，每条车道来 12 辆，每轮都放不完 -> 绿灯不够
第 12 街北向直行：绿灯 50 秒，每轮只来几辆车，早早放完 -> 绿灯有空
"""
import csv
from pathlib import Path

BASE = (1163018600, 1163030300)
CYCLE = 100.0
# (路口名, Int_ID, 方向, 路段, 红灯结束后绿灯几秒, 每轮几辆排队, 每轮几辆后到不停的)
PLAN = [('10th', 1, 'SB', 2, 30, 8, 3), ('11th', 2, 'NB', 2, 40, 6, 5), ('11th', 2, 'SB', 3, 12, 12, 0),
        ('12th', 3, 'NB', 3, 50, 4, 8), ('12th', 3, 'SB', 4, 35, 10, 2), ('14th', 5, 'NB', 5, 40, 6, 4)]
GREEN_AT = 50.0      # 每轮红灯开始后第几秒变绿
LEN = 400.0          # 路段长（英尺）


def _line(t):
    return round(t * 10)


def make(folder):
    folder = Path(folder)
    sig = folder / 'signals'
    sig.mkdir(parents=True, exist_ok=True)
    green = {(n, d): g for n, _, d, _, g, _, _ in PLAN}
    for name in ('10th', '11th', '12th', '14th'):
        for d in ('NB', 'SB', 'EB', 'WB'):
            for tag in ('1245-0100', '0400-0415'):
                g = green.get((name, d), 30)
                rows = ['BG_Thru\tBY_Thru\tBR_Thru']
                rows.append(f'\t{_line(5)}\t{_line(8.6)}')                      # 开头就是绿灯，没有起点
                for k in range(12):
                    a = k * CYCLE + 8.6 + GREEN_AT
                    rows.append(f'{_line(a)}\t{_line(a + g)}\t{_line(a + g + 3.6)}')
                rows.append(f'{_line(12 * CYCLE + 60)}\t\t')                    # 最后一行没记完
                (sig / f'Peachtree_{name}_{d}_{tag}.txt').write_text('\n'.join(rows) + '\n', encoding='ascii')
    head = ['Vehicle_ID', 'Frame_ID', 'Total_Frames', 'Global_Time', 'Local_X', 'Local_Y', 'v_Vel', 'Lane_ID', 'Int_ID',
            'Section_ID', 'Direction', 'Movement']
    out = folder / 'tracks.csv'
    with out.open('w', newline='', encoding='ascii') as f:
        w = csv.writer(f)
        w.writerow(head)
        for base in BASE:
            vid = 0
            for pi, (name, iid, d, sec, g, nq, nf) in enumerate(PLAN):
                wait = []                                   # 排队的车：到达时刻
                for k in range(9):
                    red = k * CYCLE + 8.6
                    on = red + GREEN_AT
                    wait += [red + 2 + i * 2.5 for i in range(nq)]
                    room = int((g + 3 - 2) // 2)            # 每 2 秒放一辆
                    go, wait = wait[:room], wait[room:]
                    cars = [(a, on + 2 + 2 * i, True) for i, a in enumerate(go)]
                    clear = on + 2 + 2 * len(go)
                    cars += [(clear + 6 + 3 * i - 10, clear + 6 + 3 * i, False) for i in range(nf)
                             if clear + 6 + 3 * i < on + g - 1]
                    for a, x, queued in cars:
                        vid += 1
                        _car(w, base, vid, a, x, queued, iid, d, sec)
    return out, sig


def _car(w, base, vid, arrive, cross, queued, iid, d, sec):
    """每 0.1 秒一行。排队的：开到停车线前停住，过线前 1.5 秒起步。不停的：匀速 40 英尺每秒。"""
    code, sign = (2, 1) if d == 'NB' else (4, -1)
    y0 = 1000.0 * iid
    n0, n1 = round(arrive * 10), round((cross + 1.5) * 10)
    for n in range(n0, n1):
        t = n / 10
        if t >= cross:
            row = (y0 + sign * (t - cross) * 40, 40.0, 1, iid, 0)
        elif queued and arrive + 4 <= t < cross - 1.5:
            row = (y0 - sign * 20, 0.0, 1, 0, sec)
        elif queued and t >= cross - 1.5:
            row = (y0 - sign * 20 * (cross - t) / 1.5, 13.0, 1, 0, sec)
        elif queued:
            row = (y0 - sign * (20 + (LEN - 20) * (arrive + 4 - t) / 4), 60.0, 1, 0, sec)
        else:
            row = (y0 - sign * (cross - t) * 40, 40.0, 1, 0, sec)
        y, v, lane, int_id, s = row
        w.writerow([vid, n, n1 - n0, base + 100 * n, 0, round(y, 1), v, lane, int_id, s, code, 1])


if __name__ == '__main__':
    print(make(Path(__file__).resolve().parents[1] / 'data' / 'work' / 'fixture'))
