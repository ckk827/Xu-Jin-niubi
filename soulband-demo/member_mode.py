"""Host/member role switching within a single Qt window and event loop."""
import json
from urllib.parse import urlsplit
import httpx
from PySide6.QtCore import QObject, Slot


class MemberMode(QObject):
    def __init__(self, window, stack, host_view, base, notifier):
        super().__init__(window)
        self.window,self.stack,self.host_view,self.base,self.notifier=window,stack,host_view,base,notifier
        self.member=None
        self.companion=None
        # Only mirror our loopback session for native requests to this host.
        self.local_cookies = {}
        origin = urlsplit(base)
        name = f"soulband_local_{origin.port or 80}"
        def session(cookie, removed=False):
            if (bytes(cookie.name()) != name.encode() or cookie.domain().lstrip('.') != origin.hostname
                    or cookie.path() != '/api' or not cookie.isHttpOnly()):
                return
            value = bytes(cookie.value()).decode('ascii', errors='ignore')
            if not removed:
                self.local_cookies = {name: value}
            elif self.local_cookies.get(name) == value:
                self.local_cookies = {}
                if self.companion and not self.member:
                    self.companion.sync("locked", {"setup_pending": True})
        store = host_view.page().profile().cookieStore()
        store.cookieAdded.connect(session)
        store.cookieRemoved.connect(lambda cookie: session(cookie, True))
        store.loadAllCookies()

    @Slot()
    def changing_identity(self):
        if self.companion and not self.member:
            self.companion.sync(None, None)

    @Slot(str, result=bool)
    def visit_frog(self, draft=""):
        url = self.host_view.url()
        origin = f"{url.scheme()}://{url.authority()}".rstrip("/")
        if not self.companion or self.companion.stopping or self.member or origin != self.base.rstrip("/") or url.path() not in ("", "/"):
            return False
        if self.companion.waiting:
            self.companion.waiting = False
            self.companion.chat_action.setEnabled(True)
            self.companion.toggle.setEnabled(True)
        self.companion.open_chat(in_room=True)
        chat = self.companion.chat
        if draft and not chat.entry.isReadOnly():
            chat.entry.setText(draft[:1000])
        return True

    def _is_host_page(self):
        url = self.host_view.url()
        origin = f"{url.scheme()}://{url.authority()}".rstrip("/")
        return (self.companion is not None and not self.companion.stopping and not self.member
                and origin == self.base.rstrip("/") and url.path() in ("", "/"))

    @Slot(str, result=bool)
    def show_desktop_pet(self, key=""):
        if not self._is_host_page():
            return False
        self.companion.show_pet_from_ui(key)
        return True

    @Slot(result=bool)
    def hide_all_desktop_pets(self):
        if not self._is_host_page():
            return False
        self.companion.hide_pet()
        return True

    @Slot(result=str)
    def open(self):
        if self.member:
            self.stack.setCurrentWidget(self.member)
            return json.dumps({'ok':True})
        try:
            if self.host_view.url().toString().rstrip('/')!=self.base.rstrip('/'):
                raise RuntimeError('只能从本机寝室界面切换模式')
            with httpx.Client(timeout=5,trust_env=False,cookies=self.local_cookies) as client:
                result=client.get(self.base+'/api/connection/status');result.raise_for_status()
                if result.json()['enabled']:
                    raise RuntimeError('本机正在主持联机，请先关闭联机，再加入其他寝室')
                state=client.get(self.base+'/api/state');state.raise_for_status()
                if state.json().get('local_sensor',{}).get('enabled'):
                    raise RuntimeError('请先在软件内暂停本机宿主采集，再进入成员模式')
            snapshot = state.json()
            identity = snapshot["identity"]
            profile = None
            if identity.get("profile_ready") and identity["member_id"] == "m1":
                me = next(m for m in snapshot["members"] if m["id"] == "m1")
                profile = {"name": me["name"], "avatar": me.get("avatar", "initial")}
            from peer_desktop import create_member_widget
            self.member=create_member_widget(embedded=True,on_return=self.leave,local_profile=profile)
            if profile:
                self.member.member_controls["local_room"] = snapshot.get("room_id") or "initial"
            if self.companion:
                self.companion.prepare(self.member.member_controls["web"])
                self.member.companion_notify=self.companion.notify
                self.member.companion_sync=self.companion.sync
            self.stack.addWidget(self.member)
            self.notifier.stop()
            self.stack.setCurrentWidget(self.member)
            self.window.setWindowTitle('宿伴 Soulband · 加入已有寝室')
            return json.dumps({'ok':True})
        except Exception as exc:
            return json.dumps({'ok':False,'error':str(exc)},ensure_ascii=False)

    @Slot()
    def leave(self):
        if not self.member:return
        widget=self.member
        widget.shutdown_member()
        self.stack.setCurrentWidget(self.host_view)
        self.stack.removeWidget(widget)
        widget.deleteLater()
        self.member=None
        self.notifier.start(3000)
        self.window.setWindowTitle('宿伴 Soulband · 本机寝室')

    def shutdown(self):
        if self.member:self.member.shutdown_member()
