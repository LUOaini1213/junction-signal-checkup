"""一条命令重算全部洛杉矶结果。--raw 从原始轨迹开始；不加就从 data/derived/ 的小表开始。不需要大模型。"""
import subprocess
import sys

from common import ROOT

STEPS = ['choose_rule.py', 'run_lankershim.py', 'build_cards.py', 'tamper_dev.py', 'build_page.py', 'update_readme.py']
if '--raw' in sys.argv:
    STEPS.insert(0, 'prepare_lankershim.py')
for s in STEPS:
    print('==', s, flush=True)
    subprocess.run([sys.executable, str(ROOT / 'scripts' / s)], check=True, cwd=ROOT)
