# 路口配时体检单

用美国两条路的公开录像数据，做了一个给信号工程师用的小工具：地图软件只看得到一部分开着导航的车，**看到多少辆车，才敢说某个方向绿灯不够？**
在洛杉矶的数据上（规则就在这里定），把车随手抽掉、只留 2% 到 30%：它没说错过，但只在 19% 的时候开口，其余都说「车太少」或「说不准」。另一座城市的考试结果见下面。
最大的局限：数据是 2005 和 2006 年美国的短录像，每处只有 15 到 32 分钟；「标准答案」是同一套规则用全部车辆算出来的，不是工程师在现场的判断。

双击 [index.html](index.html) 就能打开，不用联网，手机上也能看。

![网页截图](docs/img/page.png)

## 一句话的规则

15 分钟大约有 9 轮红绿灯。

- 说「**绿灯不够**」：要在 **3 个不同的周期**里，各看到至少一辆车停下排队、绿灯放完还没过去。
- 说「**绿灯有空**」：要在 9 个周期里的 **8 个**，看到有车几乎不减速就过去，而且一轮没放完的都没看到。
- 看到的周期不够多：**「车太少，先别动」**。

为什么数周期，不数车？一队里的五辆车等的是同一个红灯。看到五辆都没过去，只说明那一轮没放完，不是五份证据。

## 在洛杉矶的结果（规则就是在这里定的）

全部车辆都看得到时，18 个能判断的「方向加时段」里，1 个绿灯不够，12 个有空，5 个说不准。然后假装只看得到 2%、5%、10%、20%、30% 的车，各随手抽 200 次：

| 办法 | 说对 | 说错 | 没给建议 | 开口的比例 | 说错占开口的比例 |
|---|---|---|---|---|---|
| 按周期算 | 3,431 | 0 | 14,569 | 19% | 0.0% |
| 满 15 辆才说 | 5,661 | 0 | 12,339 | 31% | 0.0% |
| 不管车多少都给建议 | 12,075 | 4,549 | 1,376 | 92% | 27.4% |
| 谁停得最久就给谁 | 898 | 6,862 | 240 | 97% | 88.4% |

「谁停得最久就给谁」每个路口每次只说一句，所以总数不同。同一批车反复抽，这些次数不是互相独立的证据。

- 按周期算，在这些抽样里**一次都没说错**，但也只在 19% 的时候开口。车越多开口越多：2% 的车时 3%，5% 的车时 10%，10% 的车时 17%，20% 的车时 30%，30% 的车时 36%。
- 唯一那个绿灯不够的方向（环球影城路口南向左转，08:45 到 09:00，来了 185 辆车），要看到大约 50 辆，才有一半的时候说得出来；看到 80 辆，才有九成。只有 10% 的车开着导航时，说得出来的只有 13%。
- 「谁停得最久就给谁」说错了 88%。它每次都要指一个方向，可大多数路口这段时间根本没有哪个方向不够；停得久常常只是红灯长。
- **简单办法在真实方向上不输**：「满 15 辆才说」同样没说错，开口还更多（31% 比 19%）。但是把真实的周期重新拼成「差一个周期才够格」的时段（合成的），它最坏会错说 58%，按周期算最坏是 4.8%。所以洛杉矶分不出胜负，由另一座城市决定推荐哪个，办法事先写死在 [设计稿](docs/design.md) 里。
- 多攒几天也不管用。把同样的周期重新拼成 2 天、4 天、8 天（合成的），「绿灯不够」并没有更容易说出来：没过去的车每轮只有几辆，看到的车少，每天都会漏掉它们。见 `results/more_days.json`。

## 在亚特兰大的考试（只跑了一次）

规则冻结以后，由另一个人在 Peachtree 街跑了一次。18 个能判断的方向和时段，标准答案是：0 个绿灯不够，9 个有空，9 个说不准。

按事先写好的及格线（说错不超过开口次数的 5%）：按周期算 **及格**。推荐：满 15 辆才说（说错没有超线，开口更多）。

| 办法 | 说对 | 说错 | 没给建议 | 开口的比例 | 说错占开口的比例 |
|---|---|---|---|---|---|
| 按周期算 | 492 | 9 | 17,499 | 3% | 1.8% |
| 满 15 辆才说 | 936 | 49 | 17,015 | 5% | 5.0% |
| 不管车多少都给建议 | 8,172 | 8,091 | 1,737 | 90% | 49.8% |
| 谁停得最久就给谁 | 0 | 7,741 | 259 | 97% | 100.0% |

「谁停得最久就给谁」每个路口每次只说一句，所以总数不同。同一批车反复抽，这些次数不是互相独立的证据。

分开看按周期算：说「绿灯不够」0 次，错 0 次；说「绿灯有空」501 次，错 9 次。把方向整组重抽，说错比例的 95% 范围是 0.0% 到 75.0%。

| 看得到的车 | 开口的比例 | 说错占开口的比例 |
|---|---|---|
| 2% | 0% | 没开过口 |
| 5% | 0% | 0.0% |
| 10% | 1% | 0.0% |
| 20% | 4% | 0.0% |
| 30% | 9% | 2.9% |

只用轨迹推算绿灯开始时刻：和官方记录比，84 次平均差 1.95 秒，11 次推不出来。

## 只看车，能不能猜出绿灯几点亮

看头几辆车什么时候起步，倒推绿灯开始的时刻。洛杉矶 92 次绿灯，平均差 1.23 秒，85% 差在 2 秒以内，另有 11 次推不出来。注意洛杉矶没有官方的变灯钟点，只有每轮绿灯几秒的报告，整体早晚几秒也是用车流对出来的，所以这个数偏乐观。真正的检验是亚特兰大，那里有官方记录。

## 大模型做什么

本机的 qwen3.5:4b 只做两件事：听懂中文问题，把算好的事实写成两三句话。**所有数字都由程序算、由程序核对**：每个数字必须和它的说法一字不差地连在一起，划掉以后剩下的文字里不许再有数字；对不上就换成固定模板。故意写错 20 个数字，拦下 20 个。

开发时试了 64 道题（40 道由另一个本机模型 gemma3:4b 写，24 道由 AI 助手写）：关键词规则答对 63 道，大模型加程序核对 62 道，只用大模型 49 道。这些题在改规则和提示词的时候都看过，不能当成绩。大模型单独用常把方向填反、替人补上没说的时段，所以路口、时段、方向都由程序再对一遍原话。**到这一步，大模型没有比关键词规则强**：路口和时段就那么几个，规则已经够用。最后推荐哪个，看封存的新题。
让它写 36 条说明，36 条一次通过核对。不过写出来的和固定模板差不多，这一步其实不用大模型也行。
封存的 40 道新题只答一次：大模型加程序核对 23 道，关键词规则 25 道。推荐：关键词规则。

三个工具（查路口、看原因、写体检单）也做成了 MCP 服务，可以接到别的助手上：`python mcp_server.py`，走标准输入输出。配套说明在 [skills/junction-signal-checkup/SKILL.md](skills/junction-signal-checkup/SKILL.md)。

## 自己跑一遍

```
pip install -r requirements.txt
python scripts/run_all.py            # 用仓库里的小表重算全部洛杉矶结果，约 3 分钟
python -m pytest -q
```

想从原始数据开始：先跑 `python scripts/download.py`（约 236 MB，免登录），再跑 `python scripts/run_all.py --raw`。
大模型那部分要本机装 Ollama 和 qwen3.5:4b，见 `scripts/ask_run.py` 和 `scripts/explain_run.py`。

测试一共 91 个。为了确认测试真的会报错，故意改坏 29 处代码，29 处都有测试变红（第一次跑时有 3 处没被发现，补了测试再整套重跑），记录在 `results/mutation.json`。

## 哪些地方不能信

- 「标准答案」和工具用的是同一套规则，差别只在看到多少车。工具说「绿灯不够」靠的是亲眼看到的车，所以和这个标准答案比，它几乎不可能说错；它真正的毛病是常常不说话。
- 三分之一、15 秒这些界线，是看过洛杉矶全部车辆的统计之后定的。洛杉矶「绿灯不够」的例子只有 1 个，太少。如果改成「一半以上的周期没放完」才算不够，这一个也会变成「说不准」。
- 没放完有时是前面的路堵住了，加绿灯没有用。工具分不出来。
- 横向小路和两头的方向拍不到排队，一律不判断。
- 加几秒、从哪里挪、加了有没有用，都没有验证过。

## 数据和许可

数据：美国交通部 NGSIM，许可 CC BY-SA 3.0，引用方式和改动说明见 [data/LICENSE-DATA.md](data/LICENSE-DATA.md)。原始文件不在仓库里。代码：MIT，Wenjie Luo（GitHub LUOaini1213），2026。规则、代码、开发用的题和核对由 AI 助手协助完成。

---

## English summary

Map apps see only some of the cars. This tool answers one question for traffic signal engineers: how many tracked cars do you need before you may say that a direction lacks green time?

The unit of evidence is the signal cycle, not the car, because cars in one queue wait at the same red light. With about 9 cycles in 15 minutes, the tool says "not enough green" only after seeing left-behind cars in 3 different cycles, and "green to spare" only after seeing free-flowing cars in 8 of 9 cycles. Otherwise it says "too few cars, leave it".

Rules were set on Lankershim Boulevard, Los Angeles (NGSIM, 2005). There, over 2% to 30% simulated tracking, it was never wrong but spoke only 19% of the time; a simple "wait for 15 cars" rule was also never wrong and spoke more (31%), but failed a synthetic worst-case test. In the one-time test on Peachtree Street, Atlanta it was wrong in 1.8% of the times it spoke, and spoke 3% of the time. The truth labels come from the same rules applied to all cars, not from an engineer. A local language model only turns a Chinese question into one of three tool calls and writes a short note; code checks every number. The tools are also available as an MCP server.

Data: U.S. DOT NGSIM, CC BY-SA 3.0. Code: MIT.
