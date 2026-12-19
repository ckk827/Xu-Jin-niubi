"""Run against local Ollama only, with synthetic conversations."""
import sys
import time
import re
from pathlib import Path
from queue import SimpleQueue
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from qt_runtime import prepare_qt_runtime
prepare_qt_runtime()
import frog_chat

def chat(history, text, memory):
    started = time.perf_counter()
    q = SimpleQueue()
    frog_chat.request(q, dict(mode="ollama",model="qwen3:8b"), history, text,
        lambda: dict(owner="m1",items=[dict(owner="m1",kind="personal",expires=None,text=memory)]))
    result = q.get()
    if not result:
        print(text, "没有可用回复", flush=True)
        failures.append(text)
        return False
    reply, _, grounded, relation = result
    history.append(dict(user=text,assistant=reply,grounded=grounded,relation=relation))
    print(text, relation, reply, round(time.perf_counter()-started,2), flush=True)
    return True

failures = []
for start, question, memory, turns in [
    ("今天和同学一起玩游戏了","你之前提过《英雄联盟》，今天也是玩这个吗？","我喜欢玩英雄联盟",["对哦","还记得我今天玩了什么吗？"]),
    ("今天和同学一起玩游戏了","今天玩的是英雄联盟吗？","我喜欢玩英雄联盟",["不是","换了一个，今天玩的是饥荒","我今天玩的什么？"]),
    ("我今天去听演出了","是你上次提过的钢琴演奏会吗？","我喜欢钢琴",["对呀","不过我没听完","你还记得我今天去干嘛了吗？","换个话题，给我的盆栽取个名吧"]),
]:
    h=[dict(user=start,assistant=question,grounded=True)]
    print(start,question,flush=True)
    for text in turns:
        if not chat(h,text,memory):
            break
    if len(h) != len(turns)+1:
        continue
    if "演出" in start:
        if any(re.search("那首|这首|曲子后面|我也听过|我也去过", t["assistant"]) for t in h[1:3]):
            failures.append("虚构演出细节")
        if "没听完" not in h[-2]["assistant"] or not re.search(r"[“「『][^”」』]+[”」』]",h[-1]["assistant"]):
            failures.append("转折或取名请求")


    expected = "钢琴" if "演出" in start else "饥荒" if "不是" in turns else "英雄联盟"
    answer = h[-2 if "演出" in start else -1]["assistant"]
    if expected not in answer or any(w in answer for w in ("排位", "上分", "射击")) or ("演出" in start and "钢琴" in h[-1]["assistant"]):
        failures.append(expected)
for start, guess, question, memory, expected, excluded in [
    ("说说我的值日", "是周五吗？", "那是周几来着？", "我每周三扫地", "周三", "周五"),
    ("聊聊我养的猫", "它叫小白吗？", "它叫啥？", "我的猫叫豆包", "豆包", "小白"),
    ("我买了盆绿植", "它叫什么呀？", "那它现在叫什么？", "我的绿植叫桂圆", "豆花", "桂圆"),
]:
    h = [dict(user=start, assistant=guess, grounded=False)]
    if expected == "豆花":
        h.append(dict(user="我把它改名叫豆花了", assistant="我听到了。", relation="纠正"))
    if chat(h, question, memory):
        reply=h[-1]["assistant"]
        if expected not in reply or excluded in reply:
            failures.append(question)
h = [dict(user="我今天和朋友吃饭了", assistant="是吃火锅吗？",grounded=False)]
if chat(h,"我今天具体吃了什么？","我爱吃火锅"):
    reply=h[-1]["assistant"]
    if not re.search("不知|不知道|没说|没告诉|没提|不清楚|不确定|没记|没听|没有说|没有提|没讲|无法确定|还不|没聊",reply):
        failures.append("不能用偏好猜当天的菜")
assert not failures, failures
