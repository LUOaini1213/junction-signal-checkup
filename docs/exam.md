# 怎么考（给考官看）

规则在标签 `frozen-before-exam` 冻结。考官不改 `checkup/`、`scripts/`、`mcp_server.py`、`docs/design.md`；脚本会检查，改过就不让考。

## 1. 亚特兰大，只跑一次

```
python scripts/exam.py traffic
```

大约一两分钟，不需要大模型。结果在 `results/exam_peachtree_*.json` 和 `results/cards_peachtree.json`，结论看 `exam_peachtree_report.json` 里的 `verdict`。跑过一次以后脚本会拒绝再跑。
原始数据要先放好：`python scripts/download.py`。

## 2. 中文新题，只答一次

题目文件每行一个 JSON：`{"id": "...", "question": "..."}`。
答案文件每行一个 JSON：`{"id", "tool", "junction", "period", "direction", "action"}`。

- `action`：`answer` 回答，`ask` 反问，`decline` 不做。
- `tool`：`check_junction` 或「查路口」，`explain_reason` 或「看原因」，`write_checkup` 或「写体检单」。
- `junction`：`P10`、`P11`、`P12`、`P14`（第 10、11、12、14 街）；洛杉矶是 `L1`（101 公路出口）、`L2`（环球影城路）、`L3`（主街）、`L4`（詹姆斯斯图尔特街）。写「第 11 街」「11th」「11」也认。
- `period`：`P-1245`、`P-1600`、`L-0828`、`L-0845`。写「12:45-13:00」「下午四点」也认。
- `direction`：车往哪边开，`NB` 往北，`SB` 往南，`EB` 往东，`WB` 往西；没有就写 `null`，写 `null` 的不查方向。

```
python scripts/exam.py questions 题目.jsonl --cpu   # 要先拿大模型的锁；默认 8 分钟就停，再跑一次会接着答
python scripts/exam.py score 答案.jsonl          # 不需要大模型
```

`--cpu` 让模型在处理器上跑。显卡被别的程序占满时，在显卡上一题要几分钟，在处理器上约 4 秒。显卡空着就可以不加。

判分：`action` 要对；标准答案是 `answer` 的，工具、路口、时段也要对，写了方向的方向也要对。认不出来的写法会原样留在 `results/exam_questions_score.json` 的 `missed` 里，请先看一眼是不是写法问题。

## 3. 故意写错的数字

```
python scripts/exam.py tamper                    # 程序自己造 20 条
python scripts/exam.py check-texts 文件.jsonl     # 考官自己写
```

自己写的文件每行：`{"period", "junction", "direction", "move": "T 或 L", "share": 0.2, "text": "..."}`。要先跑完第 1 步，才有亚特兰大的卡片。

## 4. 写进网页和说明

```
python scripts/build_page.py
python scripts/update_readme.py
python -m pytest -q
```

加 `--rehearsal` 可以先用假数据彩排：`python scripts/exam.py traffic --rehearsal`，结果只写到 `data/work/`。
