"""脚本共用的路径和小工具。"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
RAW, DERIVED, RESULTS = ROOT / 'data' / 'raw', ROOT / 'data' / 'derived', ROOT / 'results'
sys.stdout.reconfigure(encoding='utf-8')

LANK_CSV = RAW / 'lankershim' / 'NGSIM__Lankershim_Vehicle_Trajectories.csv'
LANK_SIG = (RAW / 'lankershim' / 'lankershim-boulevard-signal-timing' / 'signal-timing'
            / 'real-time-split-monitor-reports' / 'Original Text files')
PEACH_CSV = RAW / 'peachtree' / 'NGSIM_Peachtree_Vehicle_Trajectories.csv'
PEACH_SIG = (RAW / 'peachtree' / 'peachtree-street-signal-timing' / 'signal-timing'
             / 'signal-change' / 'Original Text files')


def save(path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=1) + '\n', encoding='utf-8', newline='\n')


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))
