"""一个很小的客户端：把服务当子进程拉起来，走标准输入输出，挨个试工具。"""
import asyncio
import json
import sys
from pathlib import Path

from mcp import Client
from mcp.client.stdio import StdioServerParameters

ROOT = Path(__file__).resolve().parents[1]


async def talk():
    p = StdioServerParameters(command=sys.executable, args=[str(ROOT / 'mcp_server.py')], cwd=str(ROOT))
    out = {}
    async with Client(p, read_timeout_seconds=60) as c:
        out['tools'] = sorted(t.name for t in (await c.list_tools()).tools)
        for name, args in (('check_junction', {'junction': 'L2', 'period': 'L-0845', 'share': 0.3}),
                           ('explain_reason', {'junction': 'L2', 'period': 'L-0845', 'direction': 'SB', 'share': 0.3}),
                           ('write_checkup', {'junction': 'L2', 'period': 'L-0845'}),
                           ('check_junction', {'junction': 'L2', 'period': 'P-1245'}),
                           ('list_junctions', {})):
            r = await c.call_tool(name, args)
            text = r.content[0].text
            out[name + ('' if name not in out else '_wrong_period')] = json.loads(text)
        r = await c.call_tool('check_junction', {'junction': 'P13', 'period': 'P-1245'}, )
        out['bad_junction_refused'] = bool(getattr(r, 'is_error', None) or getattr(r, 'isError', None))
    return out


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    print(json.dumps(asyncio.run(talk()), ensure_ascii=False, indent=1))
