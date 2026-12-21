import asyncio
import os
import sys
import unittest
from unittest.mock import patch
import httpx
from pathlib import Path
from queue import SimpleQueue
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from memory_recall import followup_topic, recall, context, dialogue_state, confirmation_target

def data(*texts):
    return dict(owner="m1",items=[dict(text=t,kind="personal",owner="m1",expires=None) for t in texts])

class RecallTests(unittest.TestCase):
    def test_followup_topic(self):
        h = [dict(user="聊聊我的值日", assistant="你想知道什么？", grounded=False)]
        query = followup_topic(h, "那是周几来着？")
        self.assertEqual([r["内容"] for r in recall(data("周三扫地", "周四考试"),query)], ["周三扫地"])
        self.assertFalse(followup_topic(h, "那我的考试是周几？"))
        self.assertFalse(followup_topic(h, "它叫什么？"))
        for extra in [dict(user="不是",relation="否定"),dict(user="换个话题"),dict(user="值日和考试"),
                      dict(user="查值日",tool="tasks"),dict(user="好累"),dict(user="值日改到周六")]:
            self.assertFalse(followup_topic(h+[dict(assistant="好",**extra)], "那是周几？"))
        self.assertEqual(followup_topic([dict(user="我养的猫",assistant="叫小白吗？")],"它叫啥？"),"我养的猫")

    def test_duty_topics(self):
        d = data("我每周三负责扫地", "我周六去游泳")
        for message in ("值日", "谁负责打扫寝室", "地板全是灰", "卫生任务是什么", "今天轮到谁值日"):
            self.assertEqual([r["内容"] for r in recall(d, message)], ["我每周三负责扫地"])
        self.assertFalse(recall(d, "我想玩游戏"))
        self.assertFalse(recall(d, "不想聊值日"))

    def test_semantic_eligibility(self):
        d = data("周六游泳", "我家住在海边", "我在海边", "我喜欢花生")
        d["items"][1]["expires"] = 1
        d["items"][2]["owner"] = "m2"
        with patch("memory_recall.similarities", return_value=[.75, .31]) as scores:
            self.assertEqual(recall(d, "我何时去泳池", semantic=True)[0]["内容"], "周六游泳")
            scores.assert_called_once_with("我何时去泳池", ["周六游泳", "我喜欢花生"])
            scores.return_value = [.75, .74]
            self.assertFalse(recall(d, "我何时去泳池", semantic=True))
            scores.return_value = [.52, .34]
            self.assertFalse(recall(d, "我何时去泳池", semantic=True))

    @patch("memory_recall.cache_settings.model_base_url", return_value="http://127.0.0.1:11435")
    @patch("memory_recall.httpx.post", side_effect=httpx.ConnectError("offline"))
    def test_offline(self, post, base):
        d = data("我每周三扫地")
        self.assertFalse(recall(d, "我何时去泳池", semantic=True))
        self.assertTrue(recall(d, "值日", semantic=True))
        base.return_value = "https://example.org"
        self.assertFalse(recall(d, "我何时去泳池", semantic=True))
        self.assertEqual(post.call_count, 1)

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
             dict(user="我的盆栽叫什么？", assistant="桂圆", grounded=True, relation="换题"),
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

    def test_state_scope(self):
        h=[dict(user="去听演出了",assistant="钢琴演奏会吗？",grounded=True),
           dict(user="是啊",assistant="开心吗？",relation="肯定")]
        self.assertIn("钢琴",dialogue_state(h,context(h,"刚才说了什么")))
        h.append(dict(user="换个话题，聊饮食",assistant="好",relation="换题"))
        self.assertEqual(dialogue_state(h,context(h,"继续")), "")
        self.assertEqual(len(context(h*10,"继续")),1)
        self.assertEqual(len(context([h[0]]*15,"继续")),10)

    def test_confirmed_question_only(self):
        self.assertEqual(confirmation_target("我猜是周三。今天打球吗？"), "今天打球吗")
        for question in ("看喜剧还是科幻片？", "去哪里？", "看什么电影吗？", "去吗？玩得好吗？", "我猜你去了"):
            self.assertFalse(confirmation_target(question))
            h = [dict(user="出去玩", assistant=question),
                 dict(user="对哦", assistant="好", relation="肯定")]
            self.assertFalse(dialogue_state(h, context(h, "后来呢")))

    def test_confirmation_suffix_forms(self):
        self.assertEqual(confirmation_target("你玩的是饥荒，是吧？"), "你玩的是饥荒，是吧")
        self.assertEqual(confirmation_target("你周三值日，对不对？"), "你周三值日，对不对")
        self.assertEqual(confirmation_target("你周六去打球，对不对呀？"), "你周六去打球，对不对呀")
        for question in ("你去哪里，是吧？", "你玩饥荒还是星露谷，对不对？", "你去吗？还是不去？",
                         "你去吗？玩得好吗？", "你看什么，是吧？", "你几点睡，对不对？", "或者去打球，是吧？"):
            self.assertFalse(confirmation_target(question), question)

    def test_other_owner(self):
        d = data("我的猫叫雪球", "我的猫叫橘子")
        d["items"][0]["owner"] = "m2"
        self.assertEqual([m["内容"] for m in recall(d, "猫叫什么")], ["我的猫叫橘子"])
        d["items"][0]["kind"] = "room"
        self.assertEqual([m["内容"] for m in recall(d, "我的猫叫什么")], ["我的猫叫橘子"])

    def test_limit(self):
        d=data("考试A","考试A","考试B","考试C","考试D")
        d["items"][-1]["expires"]=1
        self.assertEqual([r["内容"] for r in recall(d,"考试")],["考试A","考试B"])

    def test_history(self):
        h=[dict(user="明天考试",assistant="考试加油，晚安",grounded=True)]
        for msg in ["你为什么一直重复？","我好伤心"]:
            self.assertEqual(context(h,msg),[])
        for msg in ["对哦","不是","换了一个","那怎么准备呢？"]:
            self.assertEqual(len(context(h,msg)),1)
        self.assertFalse(context(h,"换个话题，聊聊音乐"))
        h.append(dict(user="你为什么一直重复？",assistant="考试加油"))
        self.assertEqual(context(h,"周末去哪里玩"),[])


class DialogueTurnTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import frog_chat
        cls.chat = frog_chat

    def recent(self, assistant="今天玩的是饥荒吗？"):
        return [dict(user="我今天和同学一起玩游戏了", assistant=assistant, grounded=True)]

    def test_affirmative_short_replies(self):
        for message in ("对对对", "是的是的", "就是这个", "就是它", "对哦", "是的"):
            self.assertEqual(self.chat.turn_relation(self.recent(), message, "延续"), "肯定", message)
        self.assertEqual(self.chat.turn_relation(self.recent("你玩的是饥荒，是吧？"), "对对对", "延续"), "肯定")
        ambiguous = [dict(user="我今天和同学一起玩游戏了", assistant="看喜剧还是科幻片？", grounded=True)]
        self.assertEqual(self.chat.turn_relation(ambiguous, "对哦", "延续"), "延续")

    def test_negative_short_replies(self):
        for message in ("不是的", "才不是", "不是这个", "不是那个", "没", "没有", "不是呀", "并不是"):
            self.assertEqual(self.chat.turn_relation(self.recent(), message, "延续"), "否定", message)

    def test_corrective_short_replies(self):
        for message in ("不是，换了一个", "没玩那个，今天玩的是饥荒",
                        "换别的了，今天玩星露谷", "其实玩的是星露谷"):
            for predicted in ("延续", "否定", "纠正"):
                self.assertEqual(self.chat.turn_relation(self.recent(), message, predicted),
                                 "纠正", (message, predicted))


class AnswerTraceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import frog_chat
        cls.chat = frog_chat
        cls.config = dict(mode="ollama", model="test", api_base_url="")

    def test_short_recall_followups_enter_recall_mode(self):
        chat = self.chat

        def model_result(config, task, payload, schema, **kwargs):
            self.assertIs(schema, chat.RecallReply)
            return chat.RecallReply(evidence="饥荒", reaction="nod", reply="你刚才说玩的是饥荒。")

        for message in ("那你还记得吗", "还记得吗", "刚才说玩了什么"):
            history = [dict(user="我今天和同学一起玩的是饥荒", assistant="听起来很开心呀。", grounded=True)]
            trace = {}
            with patch("engine.ollama", side_effect=model_result):
                reply, reaction, relation = asyncio.run(
                    chat.answer(self.config, history, message, trace=trace))
            self.assertEqual(reply, "你刚才说玩的是饥荒。", message)
            self.assertTrue(trace["recall_mode"], message)
            self.assertEqual(trace["raw_reply"], "你刚才说玩的是饥荒。")
            self.assertEqual(trace["final_reply"], reply)
            self.assertEqual(trace["relation"], "延续")
            self.assertFalse(trace["intervened"], trace["intervention_reasons"])

    def test_confirmed_suffix_fact_feeds_short_followup(self):
        chat = self.chat
        history = [
            dict(user="我今天和同学一起玩游戏了", assistant="你玩的是饥荒，是吧？", grounded=True),
            dict(user="对", assistant="真好呀。", grounded=True, relation="肯定"),
        ]
        trace = {}

        def model_result(config, task, payload, schema, **kwargs):
            self.assertIs(schema, chat.RecallReply)
            self.assertIn("用户已确认", payload["message"])
            return chat.RecallReply(evidence="饥荒", reaction="nod", reply="你确认过玩的是饥荒。")

        with patch("engine.ollama", side_effect=model_result):
            reply, reaction, relation = asyncio.run(
                chat.answer(self.config, history, "那你还记得吗", trace=trace))
        self.assertEqual(reply, "你确认过玩的是饥荒。")
        self.assertTrue(trace["recall_mode"])
        self.assertFalse(trace["intervened"], trace["intervention_reasons"])

    def test_recall_followup_without_evidence_is_honest(self):
        chat = self.chat
        trace = {}

        def model_result(config, task, payload, schema, **kwargs):
            self.assertIs(schema, chat.ChatReply)
            self.assertIn("没有可引用", task)
            self.assertIn("坦白不知道", task)
            return chat.ChatReply(relation="其他", reaction="nod", reply="你还没跟我说过呢，我不知道。")

        with patch("engine.ollama", side_effect=model_result):
            reply, reaction, relation = asyncio.run(
                chat.answer(self.config, [], "还记得吗", trace=trace))
        self.assertFalse(trace["recall_mode"])
        self.assertEqual(trace["relation"], relation)
        self.assertEqual(trace["final_reply"], reply)
        self.assertIn("不知道", reply)

    def test_topic_switch_clears_old_history_and_memories(self):
        chat = self.chat
        history = [dict(user="我今天和同学玩的是饥荒", assistant="听起来很开心呀。", grounded=True)]
        memories = [dict(类别="个人", 提供者="本人", 内容="我玩的是饥荒")]
        trace = {}
        calls = []

        def model_result(config, task, payload, schema, **kwargs):
            calls.append((task, payload, kwargs))
            return chat.ChatReply(relation="延续", reaction="nod", reply="好呀。")

        with patch("engine.ollama", side_effect=model_result):
            reply, reaction, relation = asyncio.run(
                chat.answer(self.config, history, "换个话题，聊点别的", memories, trace))
        task, payload, kwargs = calls[-1]
        self.assertEqual(kwargs.get("dialogue"), [])
        self.assertNotIn("饥荒", task)
        self.assertNotIn("饥荒", str(payload))
        self.assertFalse(trace["recall_mode"])
        self.assertEqual(len(memories), 1)

        from queue import SimpleQueue
        queue = SimpleQueue()

        def fetch():
            raise AssertionError("换话题后不应读取无关记忆")

        with patch.object(chat.frog_tools, "plan", return_value=None), patch("engine.ollama", side_effect=model_result):
            chat.request(queue, self.config, history, "换个话题，聊点别的", fetch=fetch)
        reply, reaction, grounded, relation = queue.get()
        self.assertFalse(grounded)

    def test_confirmation_is_not_persisted_to_long_term_memory(self):
        chat = self.chat
        history = [dict(user="我今天和同学玩游戏了", assistant="你玩的是饥荒，是吧？", grounded=True)]
        original = [dict(turn) for turn in history]
        memories = []
        trace = {}

        def model_result(config, task, payload, schema, **kwargs):
            self.assertIs(schema, chat.ChatReply)
            return chat.ChatReply(relation="延续", reaction="nod", reply="好呀。")

        with patch("engine.ollama", side_effect=model_result), patch("frog_chat.storage.mutate") as mutate:
            reply, reaction, relation = asyncio.run(
                chat.answer(self.config, history, "对", memories, trace))
        self.assertEqual(relation, "肯定")
        self.assertEqual(history, original)
        self.assertEqual(memories, [])
        mutate.assert_not_called()
        self.assertEqual(trace["raw_reply"], "好呀。")
        self.assertTrue(trace["intervened"])
        self.assertIn("postprocess:relation", trace["intervention_reasons"])

    def test_trace_records_retry_and_postprocess(self):
        chat = self.chat
        history = [dict(user="我只想说说", assistant="我在听。", grounded=True)]
        trace = {}
        replies = [
            chat.ChatReply(relation="延续", reaction="nod", reply="他怎么能这样？"),
            chat.ChatReply(relation="延续", reaction="nod", reply="你的心意没被看见，一定很难受。"),
        ]
        with patch("engine.ollama", side_effect=replies) as model:
            reply, reaction, relation = asyncio.run(
                chat.answer(self.config, history, "我认真给他准备了礼物，他一句谢谢都没说。", trace=trace))
        self.assertEqual(model.call_count, 2)
        self.assertEqual(reply, "你的心意没被看见，一定很难受。")
        self.assertEqual(trace["raw_reply"], "他怎么能这样？")
        self.assertEqual(trace["final_reply"], reply)
        self.assertTrue(trace["intervened"])
        self.assertEqual(trace["intervention_reasons"], ["retry:unexpected_question"])
        self.assertEqual(relation, trace["relation"])

        trace = {}
        with patch("engine.ollama", return_value=chat.ChatReply(
                relation="延续", reaction="nod", reply="晚安，做个好梦。")):
            reply, reaction, relation = asyncio.run(
                chat.answer(self.config, [], "晚安奶蛙", trace=trace))
        self.assertEqual(reaction, "nap")
        self.assertEqual(relation, "其他")
        self.assertTrue(trace["intervened"])
        self.assertIn("postprocess:reaction", trace["intervention_reasons"])
        self.assertIn("postprocess:relation", trace["intervention_reasons"])

if __name__=="__main__" and "--live" in sys.argv:
    from qt_runtime import prepare_qt_runtime
    prepare_qt_runtime()
    import frog_chat
    h=[dict(user="明天考试",assistant="考试加油，晚安",grounded=True)]
    for msg in ["你为什么一直重复？","我好伤心","我的盆栽叫什么？","我的考试是哪天？"]:
        q=SimpleQueue()
        frog_chat.request(q,dict(mode="ollama",model=os.getenv("SOULBAND_TEST_MODEL","qwen3:8b")),h,msg,lambda:data("我明天考试","我的盆栽叫桂圆"))
        reply,_,flag,relation=q.get()
        print(msg,reply,flag,flush=True)
        if msg in ["你为什么一直重复？","我好伤心"]:
            assert not flag and "考试" not in reply and "晚安" not in reply
        else:
            assert flag and ("桂圆" if "盆栽" in msg else "明天") in reply
        h.append(dict(user=msg,assistant=reply,grounded=flag,relation=relation))

if __name__ == "__main__" and "--embedding" in sys.argv:
    d = data("我每周三负责扫地", "我每周六去游泳", "我明天考试", "我的盆栽叫桂圆")
    assert not recall(d, "我什么时候去泳池？")
    assert [r["内容"] for r in recall(d, "我什么时候去泳池？", semantic=True)] == ["我每周六去游泳"]
    assert not recall(d, "明天想去散步", semantic=True)
    print("Local embedding OK")
