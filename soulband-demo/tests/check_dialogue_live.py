"""Run against local Ollama only, with synthetic conversations."""
import sys
from pathlib import Path
from queue import SimpleQueue
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from qt_runtime import prepare_qt_runtime
prepare_qt_runtime()
import frog_chat

def chat(history, text, memory):
    q = SimpleQueue()
    frog_chat.request(q, dict(mode="ollama",model="qwen3:8b"), history, text,
        lambda: dict(owner="m1",items=[dict(owner="m1",kind="personal",expires=None,text=memory)]))
    result = q.get()
    assert result, text
    reply, _, grounded, relation = result
    history.append(dict(user=text,assistant=reply,grounded=grounded,relation=relation))
    print(text, relation, reply, flush=True)

failures = []
for start, question, memory, turns in [
    ("今天和同学一起玩游戏了","你之前提过《英雄联盟》，今天也是玩这个吗？","我喜欢玩英雄联盟",["对哦","还记得我今天玩了什么吗？"]),
    ("今天和同学一起玩游戏了","今天玩的是英雄联盟吗？","我喜欢玩英雄联盟",["不是","换了一个，今天玩的是饥荒","我今天玩的什么？"]),
    ("我今天去听演出了","是你上次提过的钢琴演奏会吗？","我喜欢钢琴",["对呀","不过我没听完","你还记得我今天去干嘛了吗？","换个话题，给我的盆栽取个名吧"]),
]:
    h=[dict(user=start,assistant=question,grounded=True)]
    print(start,question,flush=True)
    for text in turns:
        chat(h,text,memory)


    expected = "钢琴" if "演出" in start else "饥荒" if "不是" in turns else "英雄联盟"
    answer = h[-2 if "演出" in start else -1]["assistant"]
    if expected not in answer or any(w in answer for w in ("排位", "上分", "射击")) or ("演出" in start and "钢琴" in h[-1]["assistant"]):
        failures.append(expected)
assert not failures, failures
