"""第 4 步：把洛杉矶每个方向的证据整理成卡片，给工具和网页用。只需要 data/derived/。"""
import pandas as pd

from common import DERIVED, RESULTS, read, save
from checkup import cards, cycles, words

p = pd.read_csv(DERIVED / 'lankershim_passes.csv')
s = pd.read_csv(DERIVED / 'lankershim_signals.csv')
units = cycles.build_units(p, s, 'lankershim', read(DERIVED / 'lankershim_meta.json')['visible_ft'])
out = cards.build(units)
save(RESULTS / 'cards_lankershim.json', out)
bad = [c['id'] for c in out if 'K' in c and words.check(words.template(c), c)]
print(len(out), '张卡片；固定模板自己都通不过核对的：', bad)
for c in out:
    if c['share'] in (0.2, 1.0) and c['junction'] == 'L2':
        print(c['share'], words.template(c))
