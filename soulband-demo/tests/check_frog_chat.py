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
with patch("frog_chat.answer", return_value=("好的", "nod")):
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
from frog_chat import ChatReply, choose_action
assert ChatReply(reply="ok", reaction="carry").reaction=="nod"
assert choose_action("奶蛙，我要睡了，晚安", "nod")=="nap"
assert choose_action("你好呀奶蛙！", "nod")=="wave"
assert choose_action("我不是要说晚安", "tilt")=="tilt"
assert choose_action("我不开心，别笑我", "tickle")=="nuzzle"
pet = bridge.pet
pet.show()
pet.act("idle")
chat.move(pet.x()-chat.width(), pet.y())
with patch("frog_chat.request"):
    chat.entry.setText("你在听吗")
    chat.send()
    pet.next_idle = pet.nap_at = 0
    QTest.qWait(180)
    assert pet.look[0]<0 and pet.action=="idle"
    chat.reset()
for action in ("nod", "wave", "nuzzle", "tickle", "tilt", "stretch", "nap"):
    pet.act("idle")
    with patch("frog_chat.answer", return_value=("收到", action)):
        send("测试动作")
    assert pet.action==action, pet.action
    pet.start -= 320
    QTest.qWait(120)
    assert not chat.avatar.pixmap().isNull()
pet.act("carry")
chat.replied.emit("wave")
assert pet.action=="carry"
pet.act("idle")
pet.quiet=True
chat.replied.emit("tickle")
assert pet.action=="idle"
pet.quiet=False
chat.reset()
# Check the full request path without letting invented assistant history become evidence.
from queue import SimpleQueue
import frog_chat
def check_fact(message, memory="", previous="我今天和同学一起玩游戏了"):
    queue = SimpleQueue()
    history = [dict(user=previous, assistant="我看到你练射击了，上周快递还没到。", grounded=True)]
    items = [dict(text=memory, kind="personal", owner="m1", expires=None)] if memory else []
    with patch("engine.ollama", side_effect=AssertionError("unexpected inference")):
        frog_chat.request(queue, dict(mode="ollama",model="qwen3:8b"), history, message,
                          lambda: dict(owner="m1",items=items))
    result = queue.get()
    assert result and "射击" not in result[0] and "快递" not in result[0], result
    return result[0]

question = "你知道我玩的什么吗"
assert "不知道" in check_fact(question)
assert "《泰拉瑞亚》" in check_fact("我今天和同学一起玩游戏了", "我最喜欢玩泰拉瑞亚", "你好")
assert "不知道" in check_fact(question, "我明天考试")
assert "饥荒" in check_fact(question, previous="我刚刚和朋友玩了饥荒")
assert "《泰拉瑞亚》" in check_fact(question, "我今天和同学玩了《泰拉瑞亚》")
assert "《瓦罗兰特》" in check_fact(question, "我喜欢玩的游戏是瓦罗兰特")
hint = check_fact(question, "我爱玩原神")
assert "原神" in hint and "？" in hint
assert "不知道" in check_fact("你说的是哪件烦心事", previous="你好")
assert "对不起" in check_fact("这是谁说的，你别瞎编")
if "--live" in sys.argv:
    send("今天终于交完了课程设计，想给我的小盆栽取名叫豆花。")
    assert chat.history, chat.status.text()
    send("还记得我的盆栽叫什么吗？")
    print(chat.history)
    assert len(chat.history)==2 and "豆花" in chat.history[-1]["assistant"]
    QTest.qWait(250)
    chat.grab().save(str(data / "frog-chat.png"))
    assert "豆花" not in str(storage.read())
bridge.context = (False,"m1")
bridge.sync(None,None)
assert not chat.isVisible() and not chat.history
bridge.shutdown()
print("OK")
