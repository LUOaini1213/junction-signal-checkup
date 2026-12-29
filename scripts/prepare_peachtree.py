"""把亚特兰大原始轨迹和变灯记录变成两张小表，存进 data/derived/，好让别人不下载原始数据也能重算考试。考完才加的。"""
from common import DERIVED, PEACH_CSV, PEACH_SIG, save
from checkup import load, signals

d = load.read_tracks(PEACH_CSV, 'peachtree')
vis = load.visible_length(d, 'peachtree')
p = load.passes(d, 'peachtree')
sig, notes = signals.peachtree(PEACH_SIG, p)
p.to_csv(DERIVED / 'peachtree_passes.csv', index=False, lineterminator='\n')
sig.to_csv(DERIVED / 'peachtree_signals.csv', index=False, lineterminator='\n')
save(DERIVED / 'peachtree_meta.json', {'visible_ft': vis, 'left_turn_uses': notes, 'cars': int(d.car.nunique())})
print(len(p), len(sig), d.car.nunique())
