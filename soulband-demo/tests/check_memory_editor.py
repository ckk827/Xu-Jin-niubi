"""Test the desktop memory editor with an isolated host and optional local Ollama."""
import os
import sys
import time
import uuid
from pathlib import Path
from types import SimpleNamespace

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
os.environ["SOULBAND_DB"] = str(root / "tests/.data" / f"frog-{uuid.uuid4().hex}.sqlite3")

from qt_runtime import prepare_qt_runtime
prepare_qt_runtime()
from PySide6.QtWidgets import QApplication, QWidget, QSystemTrayIcon
from PySide6.QtTest import QTest
from PySide6.QtCore import Qt
import desktop
import storage
import memory_ui
from companion import Companion
from desktop_launcher import stop_child
import socket

storage.mutate(lambda s:s.update(mode="ollama",model="qwen3:8b"))
with socket.socket() as sock:
    sock.bind(("127.0.0.1",0))
    desktop.URL = "http://127.0.0.1:"+str(sock.getsockname()[1])
server = desktop.ensure_server()


def wait_until(test, timeout=10):
    deadline=time.monotonic()+timeout
    while not test():
        assert time.monotonic()<deadline
        QTest.qWait(50)


try:
    app=QApplication([])
    window=QWidget()
    tray=QSystemTrayIcon(window)
    bridge=Companion(window,tray,trial=True)
    bridge.mode=SimpleNamespace(base=desktop.URL,member=None)
    bridge.context=(False,"m1")
    bridge.open_chat()
    chat=bridge.chat
    if os.getenv("SOULBAND_TEST_MODEL") == "qwen3:8b":
        chat.switch_model(1)
        assert chat.config["model"]=="qwen3:8b" and storage.read()["model"]=="qwen3:8b"
    chat.entry.setText("我的盆栽叫豆花")
    editor=memory_ui.Editor(chat,memory_ui.connection(bridge))
    editor.show()
    wait_until(lambda:editor.queue is None)
    assert editor.text.text()=="我的盆栽叫豆花"
    QTest.mouseClick(editor.save,Qt.LeftButton)
    wait_until(lambda:editor.queue is None)
    assert editor.items.count()==1
    editor.items.setCurrentRow(0)
    editor.text.setText("我的盆栽叫桂圆")
    QTest.mouseClick(editor.save,Qt.LeftButton)
    wait_until(lambda:editor.queue is None)
    assert editor.data["items"][0]["text"]=="我的盆栽叫桂圆"
    editor.kind.setCurrentIndex(2)
    QTest.qWait(200)
    editor.grab().save(str(root/"tests/.data/memory-editor.png"))
    editor.close()
    chat.close()
    bridge.open_chat()
    assert not chat.history
    if "--live" in sys.argv:
        chat.entry.setText("我的盆栽叫什么名字？")
        chat.send()
        wait_until(lambda:chat.queue is None,130)
        print(chat.history)
        assert "桂圆" in chat.history[-1]["assistant"]
    bridge.shutdown()
    print("ok")
finally:
    stop_child(server)
