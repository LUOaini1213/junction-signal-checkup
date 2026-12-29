"""第 1 步：把洛杉矶原始轨迹和绿灯报告变成两张小表，存进 data/derived/。需要原始数据。"""
from common import DERIVED, LANK_CSV, LANK_SIG, save
from checkup import load, signals

d = load.read_tracks(LANK_CSV, 'lankershim')
vis = load.visible_length(d, 'lankershim')
p = load.passes(d, 'lankershim')
sig, fits = signals.lankershim(LANK_SIG, p)
DERIVED.mkdir(parents=True, exist_ok=True)
p.to_csv(DERIVED / 'lankershim_passes.csv', index=False, lineterminator='\n')
sig.to_csv(DERIVED / 'lankershim_signals.csv', index=False, lineterminator='\n')
save(DERIVED / 'lankershim_meta.json', {'visible_ft': vis, 'signal_fit': fits, 'cars': int(d.car.nunique())})
print(vis, fits, len(p), len(sig), d.car.nunique())
