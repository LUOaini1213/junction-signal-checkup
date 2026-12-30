# 路口配时体检单

用美国两条路的公开录像数据，做了一个给信号工程师用的小工具：地图软件只看得到一部分开着导航的车，**看到多少辆车，才敢说某个方向绿灯不够？**
{{headline}}
最大的局限：**亚特兰大没有一个方向真的绿灯不够，洛杉矶也只有 1 个**，所以最想回答的那句话还不能说已经验证。数据是 2005 和 2006 年美国的短录像，每处只有 15 到 32 分钟；「标准答案」是同一套规则用全部车辆算出来的，不是工程师在现场的判断。

**在线打开：<https://luoaini1213.github.io/junction-signal-checkup/>**，手机上也能看。下载后双击 [index.html](index.html)，不用联网也能打开。

![网页截图](docs/img/page.png)

## 一句话的规则

15 分钟大约有 9 轮红绿灯。

- 说「**绿灯不够**」：要在 **{{need_short_9}} 个不同的周期**里，各看到至少一辆车停下排队、绿灯放完还没过去。
- 说「**绿灯有空**」：要在 9 个周期里的 **{{need_spare_9}} 个**，看到有车几乎不减速就过去，而且一轮没放完的都没看到。
- 看到的周期不够多：**「车太少，先别动」**。

亚特兰大的录像正好 15 分钟，头尾不完整的那两轮不算，只剩 7 到 8 个周期，「有空」要看到其中 6 到 7 个。

为什么数周期，不数车？一队里的五辆车等的是同一个红灯。看到五辆都没过去，只说明那一轮没放完，不是五份证据。

## 在洛杉矶的结果（规则就是在这里定的）

全部车辆都看得到时，{{lk_units}} 个能判断的「方向加时段」里，{{lk_short}} 个绿灯不够，{{lk_spare}} 个有空，{{lk_unsure}} 个说不准。然后假装只看得到 2%、5%、10%、20%、30% 的车，各随手抽 {{draws}} 次：

{{methods_table}}

- 按周期算，在这些抽样里**一次都没说错**，但也只在 {{lk_spoke}} 的时候开口。车越多开口越多：{{lk_by_rate}}。
- 唯一那个绿灯不够的方向（环球影城路口南向左转，08:45 到 09:00，来了 {{hard_all}} 辆车），要看到大约 {{hard_half}} 辆，才有一半的时候说得出来；看到 {{hard_90}} 辆，才有九成。只有 10% 的车开着导航时，说得出来的只有 {{hard_10}}。
- 「谁停得最久就给谁」说错了 {{longest_wrong}}。它每次都要指一个方向，可大多数路口这段时间根本没有哪个方向不够；停得久常常只是红灯长。
- **简单办法在真实方向上不输**：「满 {{least}} 辆才说」同样没说错，开口还更多（{{by_count_spoke}} 比 {{lk_spoke}}）。但是把真实的周期重新拼成「差一个周期才够格」的时段（合成的），它最坏会错说 {{by_count_worst}}，按周期算最坏是 {{cycle_worst}}。所以洛杉矶分不出胜负，由另一座城市决定推荐哪个，办法事先写死在 [设计稿](docs/design.md) 里。
- 多攒几天看来也不管用。把同样的周期重新拼成 2 天、4 天、8 天（合成的），「绿灯不够」并没有更容易说出来：没过去的车每轮只有几辆，看到的车少，每天都会漏掉它们。见 `results/more_days.json`。

{{exam_section}}

## 只看车，能不能猜出绿灯几点亮

看头几辆车什么时候起步，倒推绿灯开始的时刻。洛杉矶 {{gs_n}} 次绿灯，平均差 {{gs_err}} 秒，{{gs_2s}} 差在 2 秒以内，另有 {{gs_miss}} 次推不出来。注意洛杉矶没有官方的变灯钟点，只有每轮绿灯几秒的报告，整体早晚几秒也是用车流对出来的，所以这个数偏乐观。亚特兰大有官方记录，成绩在上一节。

## 大模型做什么

本机的 qwen3.5:4b 只做两件事：听懂中文问题，把算好的事实写成两三句话。**所有数字都由程序算、由程序核对**：每个数字必须和它的说法一字不差地连在一起，划掉以后剩下的文字里不许再有数字；对不上就换成固定模板。

{{questions_section}}

三个工具（查路口、看原因、写体检单）也做成了 MCP 服务，可以接到别的助手上：`python mcp_server.py`，走标准输入输出。配套说明在 [skills/junction-signal-checkup/SKILL.md](skills/junction-signal-checkup/SKILL.md)。

## 自己跑一遍

```
pip install -r requirements.txt
python scripts/run_all.py            # 用仓库里的小表重算洛杉矶的结果，核对亚特兰大的成绩，约 3 分钟
python -m pytest -q
```

想从原始数据开始：先跑 `python scripts/download.py`（约 236 MB，免登录），再跑 `python scripts/run_all.py --raw`。`python scripts/independent_check.py` 是另写的一份核对程序，不引用本项目的代码。
考试是在标签 `frozen-before-exam` 那一版上跑的，考完改过什么都写在 [docs/exam.md](docs/exam.md) 里。
大模型那部分要本机装 Ollama 和 qwen3.5:4b，见 `scripts/ask_run.py` 和 `scripts/explain_run.py`。

测试一共 {{n_tests}} 个。为了确认测试真的会报错，故意改坏 {{mut_n}} 处代码，{{mut_caught}} 处都有测试变红，记录在 `results/mutation.json`。这不是一次就做到的：开发时第一次跑漏了 {{mut_missed}} 处；考试时又新想了 {{mut_exam}} 处，冻结的那一版漏了 {{mut_exam_missed}} 处，多半在读原始文件的部分。补了测试再整套重跑，才是现在的样子。

## 哪些地方不能信

- 「标准答案」和工具用的是同一套规则，差别只在看到多少车。工具说「绿灯不够」靠的是亲眼看到的车，所以和这个标准答案比，它几乎不可能说错；它真正的毛病是常常不说话。
- 三分之一、15 秒这些界线，是看过洛杉矶全部车辆的统计之后定的。「绿灯不够」的例子两座城市加起来只有 {{lk_short}} 个，太少。如果改成「一半以上的周期没放完」才算不够，这一个也会变成「说不准」。
- 没放完有时是前面的路堵住了，加绿灯没有用。工具分不出来。
- 横向小路和两头的方向拍不到排队，一律不判断。
- 加几秒、从哪里挪、加了有没有用，都没有验证过。
- 每轮绿灯放走几辆、剩下几辆，只有全部车都看得到时才数得出来，网页上有；用一部分车回答问题时，工具不报这两个数。
- 听问题的规则只认这八个路口、四个时段的说法，换个说法、写错字就可能听不懂。

## 数据和许可

数据：美国交通部 NGSIM，许可 CC BY-SA 3.0，引用方式和改动说明见 [data/LICENSE-DATA.md](data/LICENSE-DATA.md)。原始文件不在仓库里。代码：MIT，Wenjie Luo（GitHub LUOaini1213），2026。规则、代码、题目、考试和核对由 AI 助手协助完成。

---

## English summary

Map apps see only some of the cars. This tool answers one question for traffic signal engineers: how many tracked cars do you need before you may say that a direction lacks green time?

The unit of evidence is the signal cycle, not the car, because cars in one queue wait at the same red light. With about 9 cycles in 15 minutes, the tool says "not enough green" only after seeing left-behind cars in {{need_short_9}} different cycles, and "green to spare" only after seeing free-flowing cars in {{need_spare_9}} of 9 cycles. Otherwise it says "too few cars, leave it".

Rules were set on Lankershim Boulevard, Los Angeles (NGSIM, 2005). There, over 2% to 30% simulated tracking, it was never wrong but spoke only {{lk_spoke}} of the time; a simple "wait for {{least}} cars" rule was also never wrong and spoke more ({{by_count_spoke}}), but failed a synthetic worst-case test. {{exam_en}} The truth labels come from the same rules applied to all cars, not from an engineer. A local language model turns a Chinese question into one of three tool calls and writes a short note; code checks every number. On 40 sealed questions it lost to plain keyword rules, so the rules are recommended. The tools are also available as an MCP server.

Data: U.S. DOT NGSIM, CC BY-SA 3.0. Code: MIT.
