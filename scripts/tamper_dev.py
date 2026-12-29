"""在洛杉矶的说明上故意写错 20 个数字，看核对程序拦下几个。考试时换亚特兰大和另一个随机种子再做一次。"""
import exam
from common import RESULTS, read, save

r = exam.tamper(read(RESULTS / 'cards_lankershim.json'), n=20, seed=1)
save(RESULTS / 'tamper_dev.json', r)
print({k: r[k] for k in r if k != 'rows'})
