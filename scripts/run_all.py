"""一条命令重算洛杉矶的全部结果，再核对考试成绩能不能重算出来。--raw 从原始轨迹开始；不加就从 data/derived/ 的小表开始。不需要大模型。"""
import subprocess
import sys

from common import ROOT

STEPS = ['choose_rule.py', 'run_lankershim.py', 'build_cards.py', 'tamper_dev.py', 'score_sealed.py',
         'check_numbers_sealed.py', 'after_exam.py',
         'build_page.py', 'update_readme.py']
if '--raw' in sys.argv:
    STEPS = ['prepare_lankershim.py', 'prepare_peachtree.py', 'independent_check.py',
             'independent_check_la.py'] + STEPS
for s in STEPS:
    print('==', s, flush=True)
    subprocess.run([sys.executable, str(ROOT / 'scripts' / s)], check=True, cwd=ROOT)
