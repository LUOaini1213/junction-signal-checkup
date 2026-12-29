"""只看车，不看信号记录，推算绿灯是几点几分几秒亮的。

想法：红灯时头几辆车停在停车线前。绿灯一亮，最前面的车先动。
把「停在停车线附近的车最后一次停下的时刻」按时间排好，相隔很近的是同一次放行，
取每一群里最早的那个（要有别的车在几秒内跟着动，免得把往前蹭一步的车当成放行），
再减去司机的反应时间，就是绿灯开始的时刻。
"""
import numpy as np

NEAR_FT = 45.0       # 停在离停车线多近算「头两辆」（英尺）
REACT = 2.0          # 秒，从绿灯亮到第一辆车速度超过每秒 5 英尺；由洛杉矶数据定，见 results/green_start.json
GROUP_GAP = 20.0     # 秒，两次起步相隔这么久以上算两次绿灯
CLEAR = 12.0         # 秒，起步后这么久以内要过停车线，才算真的放行
FOLLOW = 5.0         # 秒，后面要有别的车在这么久以内跟着动


def estimate(cars, react=REACT):
    """cars：一个方向一种转向的车。返回推算出来的绿灯开始时刻（秒）。"""
    q = cars[cars.stop1.notna() & cars.cross.notna()]
    near = (q.y_out - q.y_stop).abs() <= NEAR_FT
    q = q[near & (q.cross - q.moved <= CLEAR)]
    t = np.sort(q.moved.values)
    t = np.array([x for i, x in enumerate(t) if i + 1 < len(t) and t[i + 1] - x <= FOLLOW])
    out = []
    for i, x in enumerate(t):
        if i == 0 or x - t[i - 1] > GROUP_GAP:
            out.append(x - react)
    return np.array(out)


def compare(cars, cyc, react=REACT, window=20.0):
    """和变灯记录比：每个真的绿灯开始，前后 20 秒内找最近的推算值。返回差值（推算减记录）和没找到的个数。"""
    est = estimate(cars, react)
    diff, missed = [], 0
    for g in cyc.green.values:
        d = est - g
        d = d[np.abs(d) <= window]
        if len(d):
            diff.append(float(d[np.argmin(np.abs(d))]))
        else:
            missed += 1
    return diff, missed
