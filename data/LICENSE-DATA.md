# 数据的来源和许可

原始数据：U.S. Department of Transportation Federal Highway Administration. (2016). Next Generation Simulation (NGSIM) Vehicle Trajectories and Supporting Data. [Dataset]. Provided by ITS DataHub through Data.transportation.gov. Accessed 2026-12-29 from http://doi.org/10.21949/1504477

许可：Creative Commons Attribution-ShareAlike 3.0 Unported（署名、相同方式共享），https://creativecommons.org/licenses/by-sa/3.0/

原始文件不在这个仓库里，用 `python scripts/download.py` 下载并核对指纹。

`data/derived/`、`results/` 和 `index.html` 里的数据是从原始轨迹算出来的汇总：每辆车每次进路口一行（时刻、停多久、最低速度），以及每个方向每个周期的计数。做过的改动：丢掉逐帧位置，只留汇总；洛杉矶的变灯时刻由官方绿灯时长报告推出。这些汇总按同样的 CC BY-SA 3.0 许可分享。程序代码是 MIT 许可。
