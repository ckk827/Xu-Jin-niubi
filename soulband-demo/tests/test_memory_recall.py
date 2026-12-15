import os
import sys
import unittest
from pathlib import Path
from queue import SimpleQueue
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from memory_recall import recall, context

def data(*texts):
    return dict(owner="m1",items=[dict(text=t,kind="personal",owner="m1",expires=None) for t in texts])

class RecallTests(unittest.TestCase):
    def test_relevance(self):
        d=data("我明天考试，有点紧张","我的盆栽叫桂圆","我们周五大扫除")
        for msg in ["我好伤心","你为什么一直重复？","我明天想去散步","我的耳机在哪里","今晚吃什么","我不想聊考试","晚安"]:
            self.assertEqual(recall(d,msg),[],msg)
        for msg, word in [("明天考试怎么办","考试"),("期末考怎么准备","考试"),("我的盆栽叫什么","桂圆"),("什么时候打扫卫生","大扫除")]:
            rows=recall(d,msg)
            self.assertEqual(len(rows),1,msg)
            self.assertIn(word,rows[0]["内容"])

    def test_topic_and_switch(self):
        d = data("我喜欢周杰伦的歌", "我怕辣，吃不了辣椒", "我的盆栽叫桂圆", "我的猫叫豆包")
        for msg, fact in [("我喜欢听谁的音乐？", "周杰伦"), ("换个话题，按我的口味推荐一道晚餐吧", "怕辣"),
                          ("我家猫叫什么？", "豆包"), ("我的绿植叫什么名字？", "桂圆")]:
            self.assertEqual(len(recall(d,msg)), 1)
            self.assertIn(fact, recall(d,msg)[0]["内容"])
        self.assertFalse(recall(d,"它叫什么来着？"))
        self.assertFalse(recall(d,"你记错了，盆栽改名叫豆花了"))
        self.assertFalse(recall(d,"别再提考试了"))
        self.assertFalse(recall(d,"我该听谁的建议？"))

    def test_correction_chain(self):
        h = [dict(user="明天考试", assistant="好", grounded=True),
             dict(user="我的盆栽叫什么？", assistant="桂圆", grounded=True),
             dict(user="你记错了，它改名叫豆花了", assistant="豆花", grounded=True)]
        self.assertEqual([t["user"] for t in context(h,"那现在叫什么？")], [t["user"] for t in h[1:]])
        self.assertEqual(len(context(h,"我的盆栽叫什么？")), 2)
        self.assertEqual(context(h,"换个话题，按我的口味推荐一道晚餐吧"), [])

    def test_elliptical_game_query(self):
        d = data("室友喜欢玩饥荒","我明天考试","我爱玩原神")
        d["items"][0]["owner"] = "m2"
        msg = "你知道我玩的什么吗"
        self.assertEqual([m["内容"] for m in recall(d,msg)], ["我爱玩原神"])
        previous = dict(user="我今天和同学一起玩游戏了", assistant="开心吗", grounded=True)
        self.assertEqual(len(context([previous],msg)), 1)
        self.assertFalse(context([previous],"我好伤心"))

    def test_limit(self):
        d=data("考试A","考试A","考试B","考试C","考试D")
        d["items"][-1]["expires"]=1
        self.assertEqual([r["内容"] for r in recall(d,"考试")],["考试A","考试B"])

    def test_history(self):
        h=[dict(user="明天考试",assistant="考试加油，晚安",grounded=True)]
        for msg in ["你为什么一直重复？","我好伤心","聊聊音乐","那今晚吃什么"]:
            self.assertEqual(context(h,msg),[])
        self.assertEqual(len(context(h,"那怎么准备呢？")),1)
        h.append(dict(user="你为什么一直重复？",assistant="考试加油"))
        self.assertEqual(context(h,"周末去哪里玩"),[])

if __name__=="__main__" and "--live" in sys.argv:
    from qt_runtime import prepare_qt_runtime
    prepare_qt_runtime()
    import frog_chat
    h=[dict(user="明天考试",assistant="考试加油，晚安",grounded=True)]
    for msg in ["你为什么一直重复？","我好伤心","我的盆栽叫什么？","我的考试是哪天？"]:
        q=SimpleQueue()
        frog_chat.request(q,dict(mode="ollama",model=os.getenv("SOULBAND_TEST_MODEL","qwen3:8b")),h,msg,lambda:data("我明天考试","我的盆栽叫桂圆"))
        reply,_,flag=q.get()
        print(msg,reply,flag,flush=True)
        if msg in ["你为什么一直重复？","我好伤心"]:
            assert not flag and "考试" not in reply and "晚安" not in reply
        else:
            assert flag and ("桂圆" if "盆栽" in msg else "明天") in reply
        h.append(dict(user=msg,assistant=reply,grounded=flag))
