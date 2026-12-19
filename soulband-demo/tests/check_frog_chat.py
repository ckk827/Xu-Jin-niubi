"""Run with --live to include a real local Ollama conversation."""
import os
import sys
import time
import uuid
from pathlib import Path
from unittest.mock import patch

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
data = root / "tests/.data"
data.mkdir(exist_ok=True)
os.environ["SOULBAND_DB"] = str(data / f"chat-{uuid.uuid4().hex}.sqlite3")
os.environ["QT_QPA_PLATFORM"] = "windows"

from qt_runtime import prepare_qt_runtime
prepare_qt_runtime()
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QWidget, QSystemTrayIcon, QMessageBox
import storage
from companion import Companion

app = QApplication([])
window = QWidget()
tray = QSystemTrayIcon(window)
bridge = Companion(window, tray, trial=True)
bridge.pet.hide()

storage.mutate(lambda s: s.update(mode="ollama", model=os.getenv("SOULBAND_TEST_MODEL","qwen3:8b")))
next(a for a in bridge.menu.actions() if a.text()=="和奶蛙聊聊").trigger()
chat = bridge.chat
assert chat.isVisible()
with patch.object(bridge, "guided", True), patch.object(bridge, "context", (True, "m2")), patch(
        "frog_chat.settings", return_value={"mode":"unconfigured","model":"","api_base_url":""}):
    chat.reset()
    assert chat.config["mode"]=="ollama" and chat.config["model"]=="qwen3:8b"
chat.reset()
from PySide6.QtWidgets import QPushButton
chip = next(b for b in chat.starters.findChildren(QPushButton) if b.text()=="记一笔")
QTest.mouseClick(chip, Qt.LeftButton)
assert chat.entry.text()=="帮我记垃圾袋 20 元" and not chat.history and chat.queue is None
chat.entry.setText("我还没写完")
QTest.mouseClick(chip, Qt.LeftButton)
assert chat.entry.text()=="我还没写完"
chat.entry.clear()
original = chat.config["model"]
chat.switch_model(1)
assert chat.config["model"] == "qwen3:8b"
chat.switch_model(0)
assert chat.config["model"] == original


def send(text):
    chat.entry.setText(text)
    QTest.keyClick(chat.entry, Qt.Key_Return)
    deadline = time.monotonic() + 130
    while chat.queue is not None:
        assert time.monotonic() < deadline
        QTest.qWait(30)


with patch("frog_chat.answer", side_effect=RuntimeError):
    send("测试失败")
    assert chat.entry.text()=="测试失败" and not chat.history
with patch("frog_chat.answer", return_value=("好的", "nod", "肯定")):
    QTest.mouseClick(chat.submit, Qt.LeftButton)
    for _ in range(50):
        if not chat.queue:
            break
        QTest.qWait(30)
    assert len(chat.history)==1
chat.reset()
with patch("frog_chat.request") as worker:
    chat.entry.setText("过期")
    chat.send()
    old = chat.queue
    chat.close()
    bridge.open_chat()
    old.put("旧回复")
    QTest.qWait(150)
    assert not chat.history and chat.queue is None
with patch("frog_chat.settings", return_value=dict(mode="external",model="test",api_base_url="https://example.org")), patch.object(QMessageBox,"question",return_value=QMessageBox.No), patch("frog_chat.request") as worker:
    chat.reset()
    send("取消")
    worker.assert_not_called()
chat.reset()
from frog_chat import ChatReply, choose_action, PERCEPTION
assert ChatReply(relation="其他",reply="ok", reaction="carry").reaction=="nod"
assert choose_action("奶蛙，我要睡了，晚安", "nod")=="nap"
assert choose_action("你好呀奶蛙！", "nod")=="wave"
assert choose_action("我不是要说晚安", "tilt")=="tilt"
assert choose_action("我不开心，别笑我", "tickle")=="nuzzle"
assert choose_action("我今天累死了！", "tickle") == "nap"
assert choose_action("我不累", "nod") == "nod"
assert choose_action("快夸夸我", "nap") == "tickle"
assert choose_action("你就陪我坐一会儿吧", "stretch") == "nuzzle"
assert choose_action("不用夸夸我", "nod") == "nod"
assert not PERCEPTION.fullmatch("你听到我说不想听建议了吗")
assert choose_action("你能陪我打游戏吗", "nod") == "nod"
pet = bridge.pet
assert not pet.isVisible() and chat.room.isVisible()
chat.room.react("idle")
with patch("frog_chat.request"):
    chat.entry.setText("你在听吗")
    chat.send()
    QTest.qWait(180)
    assert chat.room.action=="tilt" and not pet.isVisible()
    chat.reset()
for action in ("nod", "wave", "nuzzle", "tickle", "tilt", "stretch", "nap"):
    with patch("frog_chat.answer", return_value=("收到", action, "延续")):
        send("测试动作")
    assert chat.room.action==action, chat.room.action
    assert not pet.isVisible() and not pet.timer.isActive()
    chat.room.start -= 320
    QTest.qWait(120)
    assert not chat.room.grab().isNull()
pet.act("carry")
chat.replied.emit("wave")
assert pet.action=="carry"
pet.act("idle")
pet.quiet=True
chat.replied.emit("tickle")
assert pet.action=="idle"
pet.quiet=False
chat.reset()
# Questions, greetings and corrections must reach the model, including short answers.
from queue import SimpleQueue
import frog_chat
for message in ("对哦","不是","换了一个","你知道我玩的什么吗","这是谁说的，你别瞎编","我今天和同学一起玩游戏了"):
    queue = SimpleQueue()
    history = [dict(user="和同学玩游戏了",assistant="今天玩的是英雄联盟吗？",grounded=True)]
    def model_result(config, task, payload, schema, **kwargs):
        if schema is frog_chat.RecallReply:
            return schema(evidence="", reaction="nod", reply="模型生成的回应")
        return schema(relation="延续", reply="模型生成的回应")

    with patch("engine.ollama", side_effect=model_result) as model:
        frog_chat.request(queue,dict(mode="ollama",model="qwen3:8b"),history,message)
        assert queue.get()[0] == "模型生成的回应"
        if message in ("对哦","不是","换了一个"):
            assert model.call_args.kwargs["dialogue"][-1]["assistant"] == history[-1]["assistant"]
# A topic can survive a short question without promoting the frog's guess to evidence.
history = [dict(user="说说我的值日", assistant="周五吗？", grounded=False)]
def saved_duty():
    return dict(owner="m1",items=[dict(text="我周三扫地",kind="personal",owner="m1",expires=None)])
with patch("frog_tools.plan",return_value=None), patch("engine.ollama",return_value=
        frog_chat.RecallReply(evidence="周三",reaction="nod",reply="你周三扫地。")) as model:
    queue=SimpleQueue()
    frog_chat.request(queue,dict(mode="ollama",model="qwen3:8b"),history,"那是周几？",saved_duty)
    assert queue.get()[0]=="你周三扫地。"
    prompt=model.call_args.args[2]["message"]
    assert "周三" in prompt and "周五" not in prompt
# Keep comforting replies and personal data out of subsequent requests for quiet company.
with patch("engine.ollama",return_value=ChatReply(relation="延续",reaction="nap",reply="听着呢。")) as model:
    history = [dict(user="我只想说说", assistant="先休息吧。")]
    frog_chat.request(queue,chat.config,history,"海报没写我的名字。")
    assert queue.get()[1]=="nod"
    assert "先休息吧" not in str(model.call_args)
    for text in ("晚安奶蛙","陪我坐一会儿","你能看见我在玩什么吗？"):
        with patch("memory_ui.connection") as fetch:
            frog_chat.request(queue,chat.config,history,text,fetch)
            assert queue.get()
            fetch.assert_not_called()
            assert "我只想说说" not in str(model.call_args)

# A denied guess is not an answer. A request for wording supersedes listening.
history = [dict(user="我去看展了", assistant="是摄影展吗？"),
           dict(user="不是", assistant="什么展呀？", relation="否定"),
           dict(user="是陶艺展", assistant="很棒！")]
with patch("engine.ollama", side_effect=[
    frog_chat.RecallReply(evidence="陶艺展", reaction="nod", reply=reply)
    for reply in ("陶艺展吗？", "你看的是陶艺展。")
]) as model:
    frog_chat.request(queue, chat.config, history, "我看的是什么展？")
    assert queue.get()[0] == "你看的是陶艺展。"
    assert model.await_count == 2
    assert "否定" in model.call_args.args[2]["message"]

history = [dict(user="我只想说说", assistant="我在听。"),
           dict(user="我排练了两周", assistant="辛苦了。")]
with patch("engine.ollama", side_effect=model_result) as model:
    frog_chat.request(queue, chat.config, history, "现在该怎么跟负责人说？")
    assert queue.get()
    assert "第一人称" in model.call_args.kwargs["system_text"]
    assert "我排练了两周" in model.call_args.args[2]["我的经历"]

# The greeting is an assistant turn, never a fabricated user/assistant pair.
with patch("engine.ollama", side_effect=model_result) as model:
    send("还不错")
    call = model.call_args
    messages = frog_chat.engine.model_messages(call.kwargs["system_text"], call.args[1],
                                               call.args[2], call.kwargs["dialogue"])
    assert [m["role"] for m in messages] == ["system", "assistant", "user"]
    assert messages[1]["content"] == frog_chat.OPENING
    assert len(chat.history) == 1
chat.reset()
with patch("engine.ollama", return_value=ChatReply(relation="延续", reply="那就好啦～今天过得怎么样呀？")) as model:
    send("还不错")
    assert model.await_count == 2 and not chat.history and chat.entry.text() == "还不错"
chat.reset()
with patch("engine.ollama", return_value=ChatReply(relation="延续", reply="我在听。")) as model:
    send("我想聊聊天")
    send("我还想聊")
    assert model.await_count == 3 and len(chat.history) == 1
chat.reset()
if "--live" in sys.argv:
    for count in (1, 2):
        send("还不错")
        assert len(chat.history) == count, chat.status.text()
        reply = chat.history[-1]["assistant"]
        print("还不错", reply, flush=True)
        assert not any(word in reply for word in ("今天过得怎么样", "？", "?"))
    assert chat.history[0]["assistant"] != chat.history[1]["assistant"]
    chat.reset()
    send("今天终于交完了课程设计，想给我的小盆栽取名叫豆花。")
    assert chat.history, chat.status.text()
    send("还记得我的盆栽叫什么吗？")
    print(chat.history)
    assert len(chat.history)==2 and "豆花" in chat.history[-1]["assistant"]
    QTest.qWait(250)
    chat.grab().save(str(data / "frog-chat.png"))
    assert "豆花" not in str(storage.read())
# Exercise the real confirmation widgets and host routes on the isolated database.
from fastapi.testclient import TestClient
import app as host_app
import frog_tools
client = TestClient(host_app.app, headers={"X-Frog-Room":"initial"})

def fetch_room(method="GET", suffix="", body=None):
    result = client.request(method, "/api/frog-memory"+suffix, json=body)
    result.raise_for_status()
    return result.json()

chat.reset()
with patch("memory_ui.connection", return_value=fetch_room):
    bill = frog_tools.Plan(tool="bill", day="不限", mine=False, pending=False, person="", subject="垃圾袋")
    with patch("frog_tools.plan", return_value=bill):
        send("记一笔垃圾袋20元")
        assert chat.confirm.isVisible() and not storage.read()["bills"]
        send("改成我和阿泽平摊")
        send("改成 21.01 元")
        assert "¥10.51" in chat.history[-1]["assistant"] and not storage.read()["bills"]
        QTest.mouseClick(chat.cancel, Qt.LeftButton)
        assert not chat.confirm.isVisible() and not storage.read()["bills"]
        send("记一笔垃圾袋20元")
        QTest.mouseClick(chat.confirm, Qt.LeftButton)
        for _ in range(250):
            if not chat.queue:
                break
            QTest.qWait(30)
        assert storage.read()["bills"][0]["total_cents"] == 2000
    if "--live-tools" in sys.argv:
        for msg, expected in [("今天轮到谁扫地？", "小林"), ("我今天还有什么事情没做？","小林"),
                              ("我还欠多少钱","5.00"), ("我刚买了20块钱的垃圾袋","确认记账")]:
            send(msg)
            print(msg, chat.history[-1], flush=True)
            assert chat.history[-1]["user"] == msg
            assert expected in chat.history[-1]["assistant"] or chat.confirm.isVisible() and expected == chat.confirm.text()
        for msg, expected in [("安排阿泽明天拖地", "确认新增待办"), ("改到下周三", "确认新增待办"),
                              ("帮我记垃圾袋20元，我和阿泽平摊", "确认记账"),
                              ("垃圾袋这笔账帮我标记已结清", "确认本人已结清"),
                              ("帮我提交诉求：晚上十一点后戴耳机", "确认公开诉求")]:
            send(msg)
            assert chat.confirm.isVisible() and chat.confirm.text() == expected, chat.history[-1]
        send("取消")
        assert not chat.confirm.isVisible()
        assert len(storage.read()["bills"]) == 1
        chat.grab().save(str(data / "frog-business.png"))
chat.reset()
def sample_covenant(state):
    state["active_id"] = "preview"
    state["proposals"] = [dict(id="preview",status="active",clauses=[
        dict(kind="general",title="周末活动",text="希望每周六下午大家可以一起打球。"),
        dict(kind="quiet",title="夜间安静",text="晚上十一点后请降低音量。", start="23:00",end="07:00"),
        dict(kind="general",title="公共卫生",text="值日结束后，清空垃圾桶并清扫公共地面。")])]
storage.mutate(sample_covenant)
with patch("memory_ui.connection", return_value=fetch_room), patch("frog_tools.plan",return_value=bill.model_copy(update={"tool":"covenant"})):
    send("我们宿舍的公约你知道吗")
    QTest.qWait(180)
    card = chat.findChild(QWidget, "covenant")
    assert card and card.isVisible() and "次日 07:00" in chat.history[-1]["assistant"]
    assert chat.scroll.verticalScrollBar().value() <= card.y()
    chat.grab().save(str(data/"covenant-chat.png"))
    card.grab().save(str(data/"covenant-card.png"))
    storage.mutate(lambda state: state["proposals"][0]["clauses"].extend(
        [dict(kind="general", title="长条款", text="请保持公共区域整洁。" * 10)] * 4))
    send("看看公约")
    QTest.qWait(200)
    long_card = chat.findChildren(QWidget, "covenant")[-1]
    bar = chat.scroll.verticalScrollBar()
    assert long_card.height() > chat.scroll.viewport().height()
    assert abs(bar.value() - long_card.y()) < 5, (bar.value(), long_card.y())
bridge.context = (False,"m1")
bridge.sync(None,None)
assert not chat.isVisible() and not chat.history
bridge.shutdown()
print("OK")
