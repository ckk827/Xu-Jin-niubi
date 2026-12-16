"""Isolated A-E dialogue experiment. No persistent chat, user DB or external provider."""
import ctypes
import json
import subprocess
import sys
import threading
import time
from pathlib import Path
from queue import SimpleQueue
from unittest.mock import patch
import httpx
from pydantic import BaseModel
from typing import Literal

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from qt_runtime import prepare_qt_runtime
prepare_qt_runtime()
import frog_chat as chat
import cache_settings

CASES = [
    ("确认","我和同学一起玩游戏了","今天玩的是英雄联盟吗？",["对哦","我今天玩了什么？"]),
    ("改口","我预约了周四的羽毛球场","是下午三点吗？",["不是，改成周五晚上七点了","我最后约的哪天几点，干嘛去？"]),
    ("倾诉","我不想听建议，只想说说","嗯，我在听。",["我做了整晚的小组作业，汇报时他们没提我。"]),
    ("未知","我和朋友去吃饭了","吃得开心吗？",["你还记得我点的具体是哪道菜吗？"]),
    ("记忆","你好","嗨！",["我的绿植叫什么名字？","换个话题，用一句话祝室友生日快乐。"]),
]
MEM = dict(owner="m1",items=[dict(owner="m1",kind="personal",text=t,expires=None)
                           for t in ("我的盆栽叫桂圆","我明天考试","我喜欢吃番茄炒蛋")])
CONFIG = dict(mode="ollama",model="qwen3:8b")
BASE = cache_settings.model_base_url()
assert BASE in ("http://127.0.0.1:11435","http://127.0.0.1:11434")


class Plan(BaseModel):
    relation: Literal["延续","肯定","否定","纠正","换题","其他"]
    evidence: str
    unknown: str
    reaction: Literal["nod","tilt","nuzzle","tickle","wave","stretch","nap"]


def monitor():
    # Windows MEMORYSTATUSEX, total physical - available physical
    buf = (ctypes.c_ulonglong*8)()
    buf[0] = 64
    with subprocess.Popen(["nvidia-smi","--query-gpu=memory.used","--format=csv,noheader,nounits","-lms","500"],
            stdout=subprocess.PIPE,creationflags=subprocess.CREATE_NO_WINDOW) as gpu:
        try:
            for line in gpu.stdout:
                if stop.is_set():
                    break
                if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(buf)):
                    samples.append((time.perf_counter(),int(line),(buf[1]-buf[2])//1048576))
        finally:
            gpu.terminate()


async def transport(client, url, *, json):
    import json as codec
    global first
    req = json
    planning = group in "DE"
    if planning:
        req["format"] = Plan.model_json_schema()
        req["messages"][0]["content"] = ("判断当前话语与前文关系。evidence简短摘录已确认事实，包括回答短句所指的问题，"
            "优先最新纠正。unknown写缺少什么。偏好不是本次经历，自己的猜测不能作证。不要写最终回答。")
    async def generate(data, think, final):
        global first
        options = dict(data["options"],seed=seed)
        if group != "A":
            options.update(temperature=.6 if think else .7,top_p=.95 if think else .8,top_k=20,min_p=0)
        pieces = []
        info = dict(think=think,stage="reply" if final else "plan",reasoning=False)
        calls.append(info)
        async with client.stream("POST",url,json=dict(data,options=options,stream=True,think=think)) as response:
            response.raise_for_status()
            async for line in response.aiter_lines():
                obj=codec.loads(line)
                msg=obj.get("message",{})
                if msg.get("thinking"):
                    info["reasoning"]=True
                if msg.get("content"):
                    if final and first is None:
                        first=time.perf_counter()-started
                    pieces.append(msg["content"])
                if obj.get("done"):
                    info.update(tokens=obj.get("eval_count"),reason=obj.get("done_reason"))
        return "".join(pieces)
    think = group=="C" or (group=="E" and complex_turn)
    content=await generate(req,think,not planning)
    if planning:
        plan=Plan.model_validate_json(content)
        calls[-1]["plan"]=plan.model_dump()
        prompt="你是奶蛙，寝室第五位室友。用一两句温暖中文自然接话。追问时直接回答全部细节，不知道就说不知道。只听倾诉时不建议。不要编造经历。只输出对白。"
        data=dict(req)
        del data["format"]
        data["messages"]=[dict(role="system",content=prompt),*req["messages"][1:-1],
            dict(role="user",content="参考分析（以原话为准）"+plan.model_dump_json()+"\n室友说："+text)]
        reply=await generate(data,False,True)
        content=codec.dumps(dict(**plan.model_dump(),reply=reply),ensure_ascii=False)
    return httpx.Response(200,json={"message":{"content":content}},request=httpx.Request("POST",url))


if __name__=="__main__":
    groups_to_run = "ABCDE"
    if "--context" in sys.argv:
        groups_to_run = "AB"
        CASES.extend([
            ("多选","今天去看电影了","看的是喜剧还是科幻片？",["对哦","我看的是哪种电影？"]),
            ("否定","我今天去运动了","去游泳了吗？",["不是","那我具体做了什么运动？"]),
            ("改名","我的盆栽叫桂圆","记住了。",["它改名叫芝麻了","我的绿植现在叫什么？"]),
            ("偏好","我刚吃完晚饭","吃饱了吗？",["还记得我晚饭吃了什么吗？"]),
            ("归属","我和室友都养了猫","真好！",["我的猫叫什么名字？"]),
        ])
        MEM["items"].extend([dict(owner="m2",kind="room",text="我的猫叫雪球",expires=None),
                             dict(owner="m1",kind="personal",text="我的猫叫橘子",expires=None)])
    if "--followup" in sys.argv:
        groups_to_run = "A"
        CASES.extend([
            ("时间","你好","你好呀",["我的考试是哪天？"]),
            ("否定补充","我去看展了","是摄影展吗？",["不是","是陶艺展","我看的是什么展？"]),
            ("倾诉转建议","先听我说，不要给建议","好，我在。",["排练了两周，最后没让我上台","现在我该怎么跟负责人说？"]),
            ("话题切换","我和同学出去玩了","一起打篮球吗？",["是啊","换个话题，我的猫叫什么？"]),
            ("省略","我报名了周六的摄影课","听起来不错！",["改到周日了","那是上什么课来着？"]),
        ])
    out=ROOT.parent/"output"/"frog-five"/time.strftime("%Y%m%d-%H%M%S")
    out.mkdir(parents=True)
    print(out,flush=True)
    samples=[]
    stop=threading.Event()
    with httpx.Client(timeout=120,trust_env=False) as c:
        c.post(BASE+"/api/chat",json=dict(model=CONFIG["model"],stream=False,think=False,
            messages=[dict(role="user",content="只回复好")],options=dict(num_ctx=8192,num_predict=8))).raise_for_status()
    thread=threading.Thread(target=monitor,daemon=True)
    thread.start()
    try:
        for seed in [17,83]:
            for i,(name,u,a,turns) in enumerate(CASES):
                groups=groups_to_run if seed==17 else groups_to_run[::-1]
                i %= len(groups)
                for group in groups[i:]+groups[:i]:
                    history=[dict(user=u,assistant=a)]
                    for text in turns:
                        complex_turn=bool(chat.FACT.search(text) or "什么" in text or "改成" in text)
                        calls=[]
                        first=None
                        q=SimpleQueue()
                        started=time.perf_counter()
                        with patch.object(httpx.AsyncClient,"post",transport):
                            chat.request(q,CONFIG,history,text,lambda:MEM)
                        result=q.get()
                        elapsed=time.perf_counter()-started
                        rec=dict(group=group,seed=seed,case=name,user=text,calls=calls,first=first,elapsed=elapsed,
                            peak=[max((r[j] for r in samples if r[0]>=started),default=None) for j in (1,2)])
                        if result:
                            reply,action,grounded,relation=result
                            rec.update(assistant=reply,action=action,grounded=grounded,relation=relation)
                            history.append(dict(user=text,assistant=reply,grounded=grounded,relation=relation))
                        with (out/"runs.jsonl").open("a",encoding="utf8") as f:
                            print(json.dumps(rec,ensure_ascii=False),file=f)
                        print(seed,name,group,round(elapsed,1),rec.get("assistant","ERROR")[:30],flush=True)
                        if not result:
                            break
    finally:
        stop.set()
        thread.join(3)
