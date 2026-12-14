"""Private, in-memory desktop chat. Only model configuration crosses the DB boundary."""
import asyncio
import json
import sqlite3
import re
from contextlib import closing
from queue import SimpleQueue
from threading import Thread

from typing import Literal, get_args
from pydantic import BaseModel, Field, field_validator

import engine
import storage
from PySide6.QtCore import Qt, QTimer, Signal

from PySide6.QtWidgets import (QDialog, QHBoxLayout, QLabel, QLineEdit, QMessageBox,
                               QPushButton, QScrollArea, QVBoxLayout, QWidget)

PERSONA = """你是宿伴里的奶蛙，寝室里的第五位室友。用自然、温暖、偶尔俏皮的中文和眼前这位室友聊天。
结合最近的对话接着聊，通常回复一到三句。对方只想倾诉时先听，想解决问题时给具体建议。
只回答问到的内容，不编造未知细节。不揣测其他室友的想法，不声称看到了设备状态、记得其他会话或已执行任何操作。你只能聊天。
输入数据中 history 是按顺序排列的过往问答，message 是当前发言。只返回 JSON，先填 reaction 再填 reply。reaction 是奶蛙回应时的肢体语言，结合上下文、否定和真实语气选择：
wave 打招呼，tickle 听到好消息或笑话开心庆祝，nuzzle 安慰难过的室友或回应亲昵，
tilt 好奇或困惑，stretch 活动身体或休息一下，nap 互道晚安，nod 赞同、认真倾听或普通回答。
对方失落时不要庆祝。用户明确邀请你做某个动作时可以配合。reply 只写自然对白，不写动作、代码或舞台提示。"""


class ChatReply(BaseModel):
    reaction: Literal["wave", "tickle", "nuzzle", "tilt", "stretch", "nap", "nod"] = "nod"
    reply: str = Field(min_length=1, max_length=2500)

    @field_validator("reaction", mode="before")
    @classmethod
    def safe_action(cls, value):
        return value if value in get_args(cls.model_fields["reaction"].annotation) else "nod"


def settings():
    with closing(sqlite3.connect(storage.DB_PATH.as_uri() + "?mode=ro", uri=True, timeout=0.3)) as conn:
        row = conn.execute("SELECT value FROM app_state WHERE id=1").fetchone()
    state = json.loads(row[0]) if row else {}
    return {k: state.get(k, "") for k in ("mode", "model", "api_base_url")}


def choose_action(message, reaction):
    # Only override for unambiguous short social cues, never a quoted or negated word.
    cue = re.sub(r"[，。！？!?,、～~\s]", "", message)
    if re.fullmatch(r"(奶蛙)?(我(要|去|先)?睡(觉)?了)?晚安[啊呀啦哦]*(奶蛙)?", cue):
        return "nap"
    if re.fullmatch(r"(奶蛙)?(嗨|哈喽|你好|早上好|早安|晚上好|hello|hi)[呀啊哇]*(奶蛙)?", cue, re.I):
        return "wave"
    if reaction == "tickle" and re.search(r"别笑我|不开心|好难过|很伤心", message):
        return "nuzzle"
    return reaction


async def answer(config, history, message):
    if config["mode"] not in ("ollama", "external"):
        raise ValueError("请选择真实模型")
    recent = []
    remaining = 3600
    for turn in reversed(history[-8:]):
        remaining -= len(turn["user"]) + len(turn["assistant"])
        if remaining < 0:
            break
        recent.insert(0, turn)
    result = await engine.ollama(config, "以奶蛙的身份回复当前发言。",
                                 {"history": recent, "message": message},
                                 ChatReply, system_text=PERSONA)
    reply = result.reply.strip()
    if reply.endswith("}") and reply.count("}") > reply.count("{"):
        reply = reply[:-1].rstrip()
    if not reply:
        raise ValueError("empty reply")
    return reply, choose_action(message, result.reaction)


def request(queue, config, history, message):
    try:
        queue.put(asyncio.run(answer(config, history, message)))
    except Exception:
        # Never put model output, request details or credentials into diagnostics.
        queue.put(None)

class Chat(QDialog):
    replied = Signal(str)

    def __init__(self, parent, pet):
        super().__init__(parent, Qt.Window | Qt.WindowCloseButtonHint | Qt.WindowStaysOnTopHint)
        self.setWindowTitle("和奶蛙聊聊 · 宿伴")
        self.resize(392, 550)
        self.setMinimumSize(330, 330)
        self.setStyleSheet("""
            QDialog, QScrollArea, QWidget#feed {background:#fffaf0; border:none}
            QLabel,QPushButton,QLineEdit {font: 14px "Microsoft YaHei UI";color:#244b42}
            QPushButton {background:#f9ebbd;border:0;border-radius:12px;padding:8px 13px}
            QPushButton:hover {background:#f8dc83}
            QPushButton#send {background:#246552;color:white;padding:11px 17px}
            QPushButton#send:hover {background:#317963}
            QPushButton#send:disabled {background:#9bb6ab}
            QLineEdit {background:white;border:1px solid #e4dcc6;border-radius:12px;padding:10px}
            QLineEdit:focus {border-color:#528970}
        """)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        header = QHBoxLayout()
        self.pet = pet
        self.avatar = QLabel()
        self.avatar.setFixedSize(48, 48)
        self.avatar.setAlignment(Qt.AlignCenter)
        self.portrait_timer = QTimer(self)
        self.portrait_timer.setInterval(100)
        self.portrait_timer.timeout.connect(self.update_portrait)
        header.addWidget(self.avatar)
        title = QLabel("奶蛙")
        title.setStyleSheet("font-size:20px;font-weight:600")
        header.addWidget(title, 1)
        clear = QPushButton("清空对话")
        clear.setAutoDefault(False)
        clear.clicked.connect(self.reset)
        header.addWidget(clear)
        layout.addLayout(header)
        self.source = QLabel()
        self.source.setTextFormat(Qt.PlainText)
        self.source.setWordWrap(True)
        self.source.setStyleSheet("font-size:12px;color:#586f62")
        layout.addWidget(self.source)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        bar = self.scroll.verticalScrollBar()
        bar.rangeChanged.connect(lambda _, end: bar.setValue(end))
        layout.addWidget(self.scroll, 1)
        self.status = QLabel()
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        row = QHBoxLayout()
        self.entry = QLineEdit()
        self.entry.setMaxLength(1000)
        self.entry.setPlaceholderText("想跟奶蛙说点什么？")
        self.entry.returnPressed.connect(self.send)
        row.addWidget(self.entry, 1)
        self.submit = QPushButton("发送")
        self.submit.setObjectName("send")
        self.submit.setAutoDefault(False)
        self.submit.clicked.connect(self.send)
        row.addWidget(self.submit)
        layout.addLayout(row)
        self.poll = QTimer(self)
        self.poll.setInterval(80)
        self.poll.timeout.connect(self.receive)
        self.reset()

    def update_portrait(self):
        if self.pet.isVisible() or self.avatar.pixmap().isNull():
            self.avatar.setPixmap(self.pet.grab().scaled(48, 48, Qt.KeepAspectRatio, Qt.SmoothTransformation))

    def showEvent(self, event):
        super().showEvent(event)
        self.update_portrait()
        self.portrait_timer.start()

    def hideEvent(self, event):
        self.portrait_timer.stop()
        super().hideEvent(event)

    def reset(self):
        self.poll.stop()
        self.queue = None
        self.pending = None
        self.config = None
        self.history = []
        self.entry.clear()
        self.busy(False)
        feed = QWidget()
        feed.setObjectName("feed")
        self.lines = QVBoxLayout(feed)
        self.lines.setContentsMargins(0, 10, 0, 10)
        self.lines.setSpacing(12)
        self.lines.addStretch()
        self.scroll.setWidget(feed)
        self.add("我在呢。今天过得怎么样？")
        self.refresh()

    def refresh(self):
        try:
            config = settings()
        except (sqlite3.Error, ValueError):
            self.source.setText("暂时读不到模型配置，请稍后重试。")
            return False
        if self.config and config != self.config:
            self.reset()
            self.status.setText("模型已切换，请重新输入。")
            return False
        self.config = config
        mode = config["mode"]
        if mode not in ("ollama", "external"):
            self.source.setText("请在宿伴「模型连接」中选择真实模型后再发送。")
            return False
        label = "本机 Ollama" if mode == "ollama" else "外部 API"
        self.source.setText(f"{label} · {config['model']}  /  关闭窗口清空对话")
        return True

    def add(self, text, mine=False):
        bubble = QLabel()
        bubble.setTextFormat(Qt.PlainText)
        bubble.setText(text)
        bubble.setWordWrap(True)

        bubble.setTextInteractionFlags(Qt.TextSelectableByMouse)
        color = "#d8efdf" if mine else "#ffedb5"
        bubble.setStyleSheet(f"background:{color};border-radius:13px;padding:10px 13px")
        bubble.setParent(self.scroll.widget())
        bubble.ensurePolished()
        width = max(bubble.fontMetrics().horizontalAdvance(line) for line in text.split("\n"))
        bubble.setFixedWidth(min(265, width + 36))
        bubble.setFixedHeight(bubble.heightForWidth(bubble.width()) + 3)
        self.lines.insertWidget(self.lines.count()-1, bubble, 0, Qt.AlignRight if mine else Qt.AlignLeft)
        return bubble

    def busy(self, value):
        self.entry.setReadOnly(value)
        self.submit.setEnabled(not value)
        self.submit.setText("发送")
        self.status.setText("奶蛙正在想……" if value else "")

    def send(self):
        text = self.entry.text().strip()
        if self.queue is not None or not text or not self.refresh():
            return
        config = self.config
        if config["mode"] == "external" and not self.history:
            ok = QMessageBox.question(self, "使用外部模型",
                f"本次对话的消息和近期上下文将发送至以下服务，是否继续？\n{config['api_base_url']}")
            if ok != QMessageBox.Yes or self.config is not config or not self.isVisible():
                return
        self.pending = self.add(text, True)
        self.entry.clear()
        self.busy(True)
        self.queue = SimpleQueue()
        Thread(target=request, args=(self.queue, config, self.history.copy(), text), daemon=True).start()
        self.poll.start()

    def receive(self):
        if self.queue is None or self.queue.empty():
            return
        self.poll.stop()
        result = self.queue.get()
        self.queue = None
        self.busy(False)
        text = self.pending.text()
        if result:
            reply, reaction = result
            self.history.append({"user": text, "assistant": reply})
            self.add(reply)
            self.replied.emit(reaction)
        else:
            self.lines.removeWidget(self.pending)
            self.pending.deleteLater()
            self.entry.setText(text)
            self.status.setText("没有收到有效回复。请检查模型连接后重试。")
            self.submit.setText("重试")
        self.pending = None
        self.entry.setFocus()

    def done(self, result):
        self.reset()
        super().done(result)
