"""把三个工具做成 MCP 服务，走标准输入输出。运行：python mcp_server.py"""
from typing import Literal, Optional

from mcp.server import MCPServer

from checkup import tools

Junction = Literal['L1', 'L2', 'L3', 'L4', 'P10', 'P11', 'P12', 'P14']
Period = Literal['L-0828', 'L-0845', 'P-1245', 'P-1600']
Direction = Optional[Literal['NB', 'SB', 'EB', 'WB']]

server = MCPServer('junction-signal-checkup', instructions=(
    '路口配时体检。只看抽到的导航车，车太少就说「车太少，先别动」。'
    '建议只写到「可考虑给某方向加几秒」，不改放行顺序，不估算能省多少时间，不会改动任何信号灯。'))


@server.tool(name='check_junction', description='查路口：给出一个路口一个时段各方向的绿灯结论，最该看的排前面。')
def check_junction(junction: Junction, period: Period, direction: Direction = None, share: float = 0.2) -> dict:
    return tools.check_junction(junction, period, direction, share)


@server.tool(name='explain_reason', description='看原因：逐个周期说明一个方向为什么是这个结论。')
def explain_reason(junction: Junction, period: Period, direction: Direction = None, share: float = 0.2) -> dict:
    return tools.explain_reason(junction, period, direction, share)


@server.tool(name='write_checkup', description='写体检单：一张表，留出采纳、退回、拿不准给工程师填。')
def write_checkup(junction: Junction, period: Period, direction: Direction = None, share: float = 0.2) -> dict:
    return tools.write_checkup(junction, period, direction, share)


@server.tool(name='list_junctions', description='列出有哪些路口和时段，以及它们的编号。')
def list_junctions() -> dict:
    return tools.catalog()


if __name__ == '__main__':
    server.run('stdio')
