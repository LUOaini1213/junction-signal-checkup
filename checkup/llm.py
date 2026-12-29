"""调用本机的大模型（Ollama），不联网、不花钱。"""
import json
import urllib.request

from . import words

URL = 'http://127.0.0.1:11434/api/generate'
MODEL = 'qwen3.5:4b'


# qwen3.5 的对话格式，关掉「思考」。自己拼好，开头固定不变的说明就能只算一次、反复用
HEAD = '<|im_start|>user\n'
TAIL = '<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n'


def _post(body, timeout):
    req = urllib.request.Request(URL, json.dumps(body).encode('utf-8'), {'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode('utf-8'))['response']


def _options(limit):
    return {'temperature': 0, 'num_predict': limit, 'seed': 1, 'presence_penalty': 0, 'stop': ['<|im_end|>']}


def on_processor(model=MODEL):
    """显卡被别的程序占满时，先叫一声让模型整个放在处理器上。这台机器上反而快得多（约 4 秒一题）。"""
    req = urllib.request.Request(URL, json.dumps({'model': model, 'options': {'num_gpu': 0}, 'keep_alive': '10m'}).encode(),
                                 {'Content-Type': 'application/json'})
    urllib.request.urlopen(req, timeout=120).read()


def warm(prefix, timeout=300):
    """先把固定不变的开头算一遍，后面的问题接着算就快了。"""
    _post({'model': MODEL, 'prompt': HEAD + prefix, 'raw': True, 'stream': False, 'keep_alive': '5m',
           'options': _options(1)}, timeout)


def call(prompt, schema, timeout=300, limit=300):
    """要求模型按表格填，返回字典。"""
    return json.loads(_post({'model': MODEL, 'prompt': HEAD + prompt + TAIL, 'raw': True, 'stream': False,
                             'keep_alive': '5m', 'format': schema, 'options': _options(limit)}, timeout))


def plain(prompt, model, timeout=300, limit=60):
    """让别的本机模型随便说一句，只在造开发题时用。"""
    return _post({'model': model, 'prompt': prompt, 'stream': False, 'keep_alive': '1m',
                  'options': {'temperature': 0, 'num_predict': limit, 'seed': 1}}, timeout)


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
        text = words.with_place(card, str(call(prompt, schema)['text']).strip())
    except (OSError, ValueError, KeyError) as e:
        return words.template(card), 'template', [f'模型没有给出可用的回答：{type(e).__name__}']
    bad = words.check(text, card)
    if bad:
        return words.template(card), 'template', bad + ['模型原话：' + text]
    return text, 'model', []
