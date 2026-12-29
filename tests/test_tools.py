import asyncio

import mcp_client
from checkup import tools


def test_tools_sort_and_refuse():
    r = tools.check_junction('L2', 'L-0845', share=1)
    assert r['rows'][0]['verdict'] == 'short' and r['rows'][0]['direction'] == 'SB' and r['rows'][0]['move'] == 'L'
    assert 'error' in tools.check_junction('P13', 'P-1245') and 'error' in tools.check_junction('L2', 'P-1245')
    assert 'error' in tools.check_junction('L2', 'L-0845', share=0.4) and 'error' in tools.check_junction('L2', 'L-0845', 'XX')


def test_reason_lists_every_cycle():
    r = tools.explain_reason('L2', 'L-0845', 'SB', share=1)
    assert len(r['cycles']) == r['K'] and sum(c['seen'] == '有车一轮没过去' for c in r['cycles']) == r['m_fail']


def test_checkup_leaves_the_decision_blank():
    t = tools.write_checkup('L2', 'L-0845')['text']
    assert '采纳、退回、拿不准' in t and t.count('| |') == 8


def test_mcp_over_stdio():
    r = asyncio.run(mcp_client.talk())
    assert r['tools'] == ['check_junction', 'explain_reason', 'list_junctions', 'write_checkup']
    assert r['check_junction'] == tools.check_junction('L2', 'L-0845', share=0.3)
    assert r['explain_reason']['direction'] == 'SB' and 'error' in r['check_junction_wrong_period']
    assert r['bad_junction_refused']
