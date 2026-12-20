"""Desktop memory editor and authenticated connection to the current dorm."""
import time
from queue import SimpleQueue
from threading import Thread

import httpx
from PySide6.QtCore import Qt, QTimer, QDateTime
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDateTimeEdit, QDialog, QHBoxLayout,
                               QLabel, QLineEdit, QListWidget, QMessageBox, QPushButton, QVBoxLayout)

KINDS = {"personal": "个人", "room": "寝室", "short": "短期"}


def connection(bridge):
    if not bridge or not bridge.mode or not bridge.context:
        return None
    remote, owner = bridge.context
    mode = bridge.mode
    if remote:
        controls = mode.member.member_controls
        account = controls["account"]
        if account.get("member_id") != owner:
            return None
        base = account["base"]
        headers = {"Authorization": "Bearer " + account["token"]}
        verify = controls["connection_context"](base)
    else:
        base = mode.base
        headers = {"X-Member-Id": owner}
        verify = True

    headers["X-Frog-Room"] = bridge.memory_room

    def room_call(method="GET", suffix="", body=None):
        with httpx.Client(timeout=6, trust_env=False, verify=verify, headers=headers,
                          cookies=None if remote else getattr(mode, "local_cookies", {})) as client:
            response = client.request(method, base + "/api/frog-memory" + suffix, json=body)
            response.raise_for_status()
            data = response.json()
            if data["owner"] != owner:
                raise ValueError("成员身份已变更")
            return data
    if not remote or not controls.get("local_room"):
        return room_call

    local_headers = {"X-Frog-Room": controls["local_room"], "X-Local-Personal": "1"}
    def call(method="GET", suffix="", body=None):
        if suffix.startswith("/business/"):
            return room_call(method, suffix, body)
        # Namespace both sets of IDs. A remote row must never address local storage.
        personal = suffix.startswith("/local-") or (not suffix and body and body["kind"] == "personal")
        if suffix and not suffix.startswith(("/local-", "/room-")):
            raise ValueError("记忆来源不明")
        if suffix and body and (body["kind"] == "personal") != personal:
            raise ValueError("不能改变记忆范围")
        if personal:
            data = room_call()
        else:
            data = room_call(method, suffix.replace("/room-", "/", 1), body)
        with httpx.Client(timeout=6, trust_env=False, headers=local_headers, cookies=getattr(mode, "local_cookies", {})) as client:
            path = mode.base + "/api/frog-memory"
            response = (client.request(method, path + suffix.replace("/local-", "/", 1), json=body)
                        if personal else client.get(path))
            local = response.raise_for_status().json()
        if local["owner"] != "m1":
            raise ValueError("本机身份已变化")
        private = [dict(r, id="local-"+r["id"], owner=owner) for r in local["items"]
                   if r["owner"] == "m1" and r["kind"] == "personal"]
        shared = [dict(r, id="room-"+r["id"]) for r in data["items"] if r["kind"] != "personal"]
        return dict(data, items=private+shared, local_personal=True)
    return call


class Editor(QDialog):
    def __init__(self, chat, call):
        super().__init__(chat)
        self.setWindowTitle("奶蛙的记忆")
        self.resize(430, 510)
        self.setStyleSheet("""
            QDialog {background:#fffaf0}
            QComboBox,QDateTimeEdit,QComboBox QAbstractItemView {
                background:white;color:#234e42;border:1px solid #b5cabe;padding:6px}
            QCheckBox,QListWidget,QListWidget::item {color:#234e42;font-size:14px}
            QPushButton:disabled {background:#eeeade;color:#746e61}
        """)
        self.call = call
        self.changed = False
        self.data = None
        self.queue = None
        layout = QVBoxLayout(self)
        self.note = QLabel()
        self.note.setTextFormat(Qt.PlainText)
        self.note.setWordWrap(True)
        layout.addWidget(self.note)
        self.items = QListWidget()
        self.items.setWordWrap(True)
        self.items.setStyleSheet("QListWidget{background:white;color:#234e42;border:1px solid #e4dcc6;border-radius:10px} QListWidget::item{padding:8px} QListWidget::item:selected{background:#daefe2;color:#21594c}")
        layout.addWidget(self.items)
        self.items.currentRowChanged.connect(self.select)
        row = QHBoxLayout()
        layout.addLayout(row)
        self.kind = QComboBox()
        self.kind.addItems(list(KINDS.values()))
        self.kind.currentIndexChanged.connect(self.scope)
        row.addWidget(self.kind)
        self.until = QDateTimeEdit()
        self.until.setCalendarPopup(True)
        self.until.setDisplayFormat("yyyy-MM-dd HH:mm")
        row.addWidget(self.until)
        self.people = QHBoxLayout()
        layout.addLayout(self.people)
        self.checks = {}
        self.text = QLineEdit()
        self.text.setPlaceholderText("写下想让奶蛙记住的事，最多 240 字")
        self.text.setMaxLength(240)
        layout.addWidget(self.text)
        self.hint = QLabel()
        self.hint.setWordWrap(True)
        layout.addWidget(self.hint)
        buttons = QHBoxLayout()
        layout.addLayout(buttons)
        self.new = QPushButton("新增")
        self.remove = QPushButton("删除")
        self.save = QPushButton("确认记住")
        for button, slot in [(self.new,self.blank),(self.remove,self.delete),(self.save,self.submit)]:
            button.setAutoDefault(False)
            button.clicked.connect(slot)
            buttons.addWidget(button)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.finish)
        self.run("GET")

    def run(self, method, suffix="", body=None):
        self.queue = queue = SimpleQueue()
        call = self.call
        def worker():
            try:
                queue.put(call(method, suffix, body))
            except Exception:
                queue.put(None)
        self.writing = method != "GET"
        self.note.setText("正在同步…")
        self.setEnabled(False)
        Thread(target=worker, daemon=True).start()
        self.timer.start(60)

    def finish(self):
        if self.queue.empty():
            return
        self.timer.stop()
        self.setEnabled(True)
        result = self.queue.get()
        self.queue = None
        if result is None:
            self.note.setText("同步失败，请检查联机状态和成员授权后重新打开。")
            self.items.setEnabled(False)
            self.save.setEnabled(False)
            self.remove.setEnabled(False)
            self.new.setEnabled(False)
            return
        self.changed |= self.writing
        self.data = result
        owner = result["owner"]
        note = ("个人记忆留在本机，寝室和短期记忆保存在当前宿主机。"
                if result.get("local_personal") else "记忆保存在宿主机，聊天时会选取相关内容。")
        self.note.setText(result["members"][owner] + " · " + note)
        self.items.clear()
        for r in result["items"]:
            author = result["members"].get(r["owner"], "室友")
            expiry = QDateTime.fromSecsSinceEpoch(r["expires"]).toString(" · MM-dd HH:mm 到期") if r["expires"] else ""
            self.items.addItem(f"{KINDS[r['kind']]} · {author}{expiry}\n{r['text']}")
        if not self.checks:
            for key, name in result["members"].items():
                if key != owner:
                    self.checks[key] = QCheckBox(name)
                    self.people.addWidget(self.checks[key])
        self.blank()
        if not self.writing:
            draft = self.parent().entry.text().strip()
            if draft and len(draft) <= 240:
                self.text.setText(draft)
        else:
            self.note.setText(result["members"][owner]+" · 已更新记忆，关闭后开始新对话。")

    def blank(self):
        self.items.setCurrentRow(-1)
        self.select(-1)
        self.text.setFocus()

    def select(self, index):
        r = self.data["items"][index] if index >= 0 else None
        editable = not r or r["owner"] == self.data["owner"]
        self.kind.setCurrentIndex(list(KINDS).index(r["kind"]) if r else 0)
        self.kind.setEnabled(not r)
        self.text.setText(r["text"] if r else "")
        self.text.setReadOnly(not editable)
        self.until.setDateTime(QDateTime.fromSecsSinceEpoch(r["expires"]) if r and r["expires"] else QDateTime.currentDateTime().addDays(1))
        self.until.setEnabled(editable)
        for key, box in self.checks.items():
            box.setChecked(bool(r and key in r["recipients"]))
            box.setEnabled(editable)
        self.save.setEnabled(editable)
        self.save.setText("保存修改" if r else "确认记住")
        self.remove.setEnabled(editable and bool(r))
        self.scope()
        if not editable:
            self.hint.setText("由室友分享，仅创建者可以修改或删除。")

    def scope(self):
        index = self.kind.currentIndex()
        self.until.setVisible(index == 2)
        for box in self.checks.values():
            box.setVisible(index == 2)
        personal = "保存在本机，换寝室后仍可使用。" if self.data and self.data.get("local_personal") else "仅当前成员可见。"
        self.hint.setText([personal, "全寝室可见，请勿填写私人内容。", "本人和勾选成员可见，到期自动失效。"][index])

    def submit(self):
        kind = list(KINDS)[self.kind.currentIndex()]
        body = dict(kind=kind, text=self.text.text().strip())
        if not body["text"]:
            self.hint.setText("请先填写记忆内容。")
            return
        if kind == "short":
            body.update(expires=self.until.dateTime().toSecsSinceEpoch(),
                        recipients=[k for k,b in self.checks.items() if b.isChecked()])
            if body["expires"] <= time.time():
                self.hint.setText("到期时间须晚于现在。")
                return
        if kind=="room" or body.get("recipients"):
            if QMessageBox.question(self,"确认共享","确认将这条记忆分享给所选范围的室友？") != QMessageBox.Yes:
                return
        i = self.items.currentRow()
        if i < 0:
            self.run("POST", body=body)
        else:
            self.run("PUT", "/" + self.data["items"][i]["id"], body)

    def delete(self):
        if QMessageBox.question(self, "删除记忆", "从奶蛙记忆中删除这条内容？") == QMessageBox.Yes:
            self.run("DELETE", "/" + self.data["items"][self.items.currentRow()]["id"])
