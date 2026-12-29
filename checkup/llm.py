"""调用本机的大模型（Ollama），不联网、不花钱。"""
import json
import urllib.request

from . import words

URL = 'http://127.0.0.1:11434/api/generate'
MODEL = 'qwen3.5:4b'


def call(prompt, schema=None, model=MODEL, timeout=240, limit=300):
    """有 schema 就要求模型按表格填，返回字典；没有就返回原话。"""
    body = {'model': model, 'prompt': prompt, 'stream': False, 'think': False,
            'keep_alive': '5m', 'options': {'temperature': 0, 'num_predict': limit, 'seed': 1}}
    if schema:
        body['format'] = schema
    req = urllib.request.Request(URL, json.dumps(body).encode('utf-8'), {'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        text = json.loads(r.read().decode('utf-8'))['response']
    return json.loads(text) if schema else text


SAY = """你给信号工程师写两三句中文说明。规矩：
1. 只能用下面给的事实，事实短语要一个字不改地抄进去，包括数字。
2. 不许写别的数字，中文数字也不许写。
3. 一定要写出结论和建议，按给的原话写。
4. 不许说能省多少时间，不许说改放行顺序。
5. 用平常说话的口气，不超过一百二十个字。
"""


def explain(card, call=call):
    """让模型写说明，程序核对，没通过就换固定模板。返回（文字，谁写的，核对出来的问题）。"""
    spot, period = words.where(card)
    if 'K' not in card:
        return words.template(card), 'template', []
    facts = '\n'.join(f'- {x}' for x in words.phrases(card))
    prompt = (f'{SAY}\n方向：{spot}\n时段：{period}\n结论：{words.verdict_word(card)}\n'
              f'建议：{words.advice(card)}\n事实短语：\n{facts}\n')
    schema = {'type': 'object', 'properties': {'text': {'type': 'string'}}, 'required': ['text']}
    try:
        text = str(call(prompt, schema)['text']).strip()
    except (OSError, ValueError, KeyError) as e:
        return words.template(card), 'template', [f'模型没有给出可用的回答：{type(e).__name__}']
    bad = words.check(text, card)
    if bad:
        return words.template(card), 'template', bad + ['模型原话：' + text]
    return text, 'model', []
