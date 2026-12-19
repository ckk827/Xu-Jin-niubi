"""Windows member client: pair, collect this session and show native notifications."""
import json
import sys
import time
import ssl
from pathlib import Path
import httpx
import lan_trust
from sensing import POLL_SECONDS, WindowsSampler, VERSION
from qt_runtime import prepare_qt_runtime

CA_FILE = Path(__file__).resolve().parent / "soulband-ca.crt"
if not CA_FILE.exists():
    CA_FILE = Path(__file__).resolve().parent / "data/tls/soulband-ca.crt"


def tls_context():
    context = ssl.create_default_context()
    if CA_FILE.exists(): context.load_verify_locations(str(CA_FILE))
    return context


def create_member_widget(host_address="https://", pair_code="", *, smoke_test=False, embedded=False, on_return=None, local_profile=None):
    from types import SimpleNamespace
    args = SimpleNamespace(host=host_address, code=pair_code, smoke_test=smoke_test)
    prepare_qt_runtime()
    from PySide6.QtCore import QTimer, QUrl, QThread, Signal, Qt
    from PySide6.QtGui import QIcon, QPixmap, QFont
    from PySide6.QtWidgets import QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLineEdit, QPushButton, QLabel, QCheckBox, QSystemTrayIcon, QMessageBox
    from PySide6.QtWebEngineWidgets import QWebEngineView
    from PySide6.QtWebEngineCore import QWebEngineScript, QWebEngineProfileBuilder, QWebEnginePage
    from PySide6.QtNetwork import QSslCertificate
    app = QApplication.instance()
    if app is None: raise RuntimeError("Create QApplication before the member widget")
    window = QWidget(); window.setWindowTitle("宿伴 · 成员 Windows 客户端 v" + VERSION); window.resize(1200, 900)
    window.setFont(QFont("Microsoft YaHei UI",10))
    layout = QVBoxLayout(window)
    form = QWidget(window)
    form_layout = QVBoxLayout(form)
    toolbar = QHBoxLayout()
    art = Path(__file__).resolve().parent / "static" / "milk"
    icon = QIcon(str(art / "brand.ico"))
    if icon.isNull():
        icon = app.windowIcon()
    window.setWindowIcon(icon)
    window.setObjectName("memberPage")
    form.setObjectName("inviteCard")
    window.setStyleSheet("""
        QWidget {color:#243d36;font-family:'Microsoft YaHei UI';font-size:15px}
        QWidget#memberPage, QMessageBox {background:#f8f7ef}
        QWidget#inviteCard {background:#fff;border-radius:24px}
        QLabel, QCheckBox {background:transparent}
        QLabel#joinTitle {font-size:24px;font-weight:600}
        QLabel#joinStatus {color:#526953}
        QLineEdit {background:#fffef8;padding:11px;border:1px solid #d5dfd4;border-radius:12px;selection-background-color:#21594c}
        QLineEdit:focus {border-color:#368366}
        QPushButton {background:#e5f3ea;color:#21594c;padding:10px 16px;border:0;border-radius:13px;font-weight:600}
        QPushButton:hover {background:#d5ebdf}
        QPushButton#joinPrimary {background:#21594c;color:white}
        QPushButton#joinPrimary:hover {background:#164638}
        QPushButton:disabled {background:#eeeee5;color:#78867f}
        QPushButton:focus {outline:1px solid #68a68d}
        QCheckBox {spacing:9px;padding:5px 0}
        QCheckBox::indicator {width:15px;height:15px;border:1px solid #849b8c;border-radius:5px;background:white}
        QCheckBox::indicator:checked {background:#21594c;border:3px solid #b7ddc9;width:11px;height:11px}
        QCheckBox:disabled {color:#78867f}
    """)
    layout.setContentsMargins(18,12,18,14)
    if embedded:
        back = QPushButton("返回本机寝室"); toolbar.addWidget(back)
        back.clicked.connect(on_return)
    apply_profile = QPushButton("使用本机资料")
    toolbar.addWidget(apply_profile)
    apply_profile.hide()
    banner = QWidget()
    banner.setStyleSheet("background:#ffedac;border-radius:16px")
    title_row = QHBoxLayout(banner)
    title_row.setContentsMargins(20,6,16,6)
    heading = QLabel("加入已有寝室")
    heading.setObjectName("joinTitle")
    title_row.addWidget(heading,1)
    mascot = QLabel()
    mascot.setPixmap(QPixmap(str(art / "icons/connect.png")).scaled(
        84,84,Qt.KeepAspectRatio,Qt.SmoothTransformation))
    title_row.addWidget(mascot)
    form_layout.addWidget(banner)
    address_label=QLabel('加入邀请' if embedded else '宿主地址或加入邀请');form_layout.addWidget(address_label)
    host = QLineEdit('' if embedded and args.host=='https://' else args.host); host.setMaxLength(20000); host.setPlaceholderText("粘贴宿主发来的加入邀请"); form_layout.addWidget(host)
    paste = QPushButton('粘贴邀请并加入');form_layout.addWidget(paste)
    manual=QCheckBox('手动填写地址和登录码');form_layout.addWidget(manual)
    code_label=QLabel('成员登录码');form_layout.addWidget(code_label)
    code = QLineEdit(pair_code); code.setMaxLength(10); code.setPlaceholderText("一次性 10 位成员登录码"); form_layout.addWidget(code)
    allow = QCheckBox("允许局域网 HTTP 样例测试；外部网络必须使用 HTTPS"); form_layout.addWidget(allow)
    if embedded:allow.hide()
    if embedded:code_label.hide();code.hide()
    else:manual.hide()
    def manual_changed(checked):
        code_label.setVisible(checked);code.setVisible(checked)
        address_label.setText('宿主地址或加入邀请' if checked else '加入邀请')
    manual.toggled.connect(manual_changed)
    collect = QCheckBox("采集这台电脑状态（可随时暂停）"); collect.setEnabled(False); toolbar.addWidget(collect)
    if embedded:collect.hide()
    connect = QPushButton("加入寝室" if embedded else "配对并打开我的寝室"); form_layout.addWidget(connect)
    connect.setObjectName("joinPrimary")
    status = QLabel("未连接");status.setTextFormat(Qt.PlainText);status.setObjectName("joinStatus");status.setWordWrap(True);status.setMaximumWidth(700); toolbar.addStretch(); toolbar.addWidget(status)
    copy_error=QPushButton('复制错误详情');toolbar.addWidget(copy_error);copy_error.hide()
    layout.addLayout(toolbar)
    form.setMinimumWidth(480)
    form.setMaximumWidth(580)
    form_layout.setContentsMargins(24,24,24,24)
    form_layout.setSpacing(12)
    layout.addStretch(2)
    layout.addWidget(form,0,Qt.AlignHCenter)
    layout.addStretch(3)
    web = QWebEngineView()
    def configure_web(pem=None):
        profile_builder = QWebEngineProfileBuilder()
        if pem is not None or CA_FILE.exists():
            if not hasattr(profile_builder, "setAdditionalTrustedCertificates"):
                raise RuntimeError("桌面依赖需要更新至 requirements.txt 要求的 Qt 版本；证书校验保持开启")
            certificates = QSslCertificate.fromData(pem.encode('ascii')) if pem else QSslCertificate.fromPath(str(CA_FILE))
            if not certificates:raise RuntimeError("未能读取宿主的公有 CA 证书")
            profile_builder.setAdditionalTrustedCertificates(certificates)
        old_page=web.page();old_profile=old_page.profile()
        owned=old_profile.parent() is window
        profile=profile_builder.createProfile("",window)
        if owned:old_page.destroyed.connect(old_profile.deleteLater)
        web.setPage(QWebEnginePage(profile,web))
    configure_web();layout.addWidget(web, 1)
    web.hide()
    tray = QSystemTrayIcon(icon, window); tray.setToolTip("宿伴 · 成员提醒"); tray.show()
    account = {}; active = {"job": None, "address": None, "sample_requested": False}; seen = set(); trust = {"base":None,"pem":None,"bases":[]}; incoming = {'invite':None}; diagnostics={}
    closing = {"value": False}
    def paste_invitation():
        value=app.clipboard().text().strip()
        try:invite=lan_trust.parse(value)
        except ValueError as exc:
            status.setText(str(exc) if value.startswith(lan_trust.PREFIX) else '请让宿主点击“复制加入邀请”，不是“复制地址”。');return
        incoming['invite']=invite;host.setText(invite['address']);code.setFocus()
        if invite.get('code'):
            code.setText(invite['code']);pair()
        else:
            manual.setChecked(True)
            status.setText('已导入旧版连接信息，请填写成员登录码；新版宿主可直接复制加入邀请。')
    paste.clicked.connect(paste_invitation)
    copy_error.clicked.connect(lambda:app.clipboard().setText(json.dumps(diagnostics,ensure_ascii=False,indent=2)))

    def connection_context(base):
        return lan_trust.context(trust["pem"]) if trust["base"]==base or base in trust['bases'] else tls_context()

    class Worker(QThread):
        finished_data = Signal(object)
        failed = Signal(object)
        def __init__(self, task):
            super().__init__(window); self.task = task
        def run(self):
            try: self.finished_data.emit(self.task())
            except Exception as exc:
                self.failed.emit({'error':str(exc),'tls':lan_trust.tls_failure(exc)})

    def run(task, done):
        if active["job"]:
            return
        worker = Worker(task); active["job"] = worker
        connect.setEnabled(False)
        worker.finished_data.connect(done)
        def failed(value):
            diagnostics.clear()
            diagnostics.update(revision=lan_trust.CONNECTION_REVISION,address=active['address'] or account.get('base') or host.text().strip(),
                               **value)
            if diagnostics['address'].startswith(lan_trust.PREFIX):
                diagnostics['address']=incoming['invite']['address'] if incoming['invite'] else '连接信息尚未解析'
            confirmed=bool(trust['pem']) and diagnostics['address'].rstrip('/') in [trust['base'],*trust['bases']]
            diagnostics['host_ca_confirmed']=confirmed
            if confirmed:diagnostics['confirmed_ca_sha256']=lan_trust.certificate(trust['pem'])['ca_sha256']
            if value['tls']:
                message='无法验证宿主证书：'+value['tls']['reason']+'。'
                if not confirmed:message+='尚未确认宿主证书，请用“粘贴连接信息”导入后再配对。'
                else:message+='已确认宿主证书，仍校验失败；请复制错误详情以便排查。'
            else:message='操作失败：'+value['error'][:180]
            status.setText(message);copy_error.show()
        worker.failed.connect(failed)
        def finish():
            active["job"] = None; worker.deleteLater()
            if not account:connect.setEnabled(True)
            if active["sample_requested"] and not closing["value"]:
                QTimer.singleShot(0, tick)
        worker.finished.connect(finish); worker.start()

    def request(path, body=None, method=None):
        with httpx.Client(timeout=10, trust_env=False, follow_redirects=False, verify=connection_context(account["base"])) as client:
            response = client.request(method or ("POST" if body is not None else "GET"), account["base"] + "/api" + path, headers={"Authorization": "Bearer " + account["token"]}, json=body)
            if not response.is_success:
                raise RuntimeError(response.json().get("detail", "连接失败"))
            return response.json()

    def paired(value, collect_on_join=False):
        copy_error.hide()
        account.update(value, sequence=0); code.clear(); connect.setEnabled(False); host.setEnabled(False)
        collect.setEnabled(True)
        if local_profile:
            apply_profile.show()
        if collect_on_join:
            collect.setChecked(True)
        script = QWebEngineScript(); script.setName("Soulband paired identity"); script.setInjectionPoint(QWebEngineScript.DocumentCreation); script.setWorldId(QWebEngineScript.MainWorld)
        script.setSourceCode("sessionStorage.setItem('soulband-token'," + json.dumps(account["token"]) + ");localStorage.setItem('soulband-member'," + json.dumps(account["member_id"]) + ");")
        web.page().scripts().insert(script); web.setUrl(QUrl(account["base"].rstrip("/") + "/?theme=milk"))
        status.setText("已配对 · " + account["member_name"] + (" · 等待首次采样" if collect.isChecked() else " · 采集未开启"))
        form.hide()
        collect.show()
        layout.setStretch(1,0)
        layout.setStretch(3,0)
        web.show()
        if embedded:
            window.window().setWindowTitle("宿伴 Soulband · " + account["member_name"] + "的寝室")

    def use_profile():
        if not local_profile or not account or closing["value"]:
            return
        dialog = QMessageBox(window)
        dialog.setWindowTitle("使用本机资料")
        dialog.setTextFormat(Qt.PlainText)
        dialog.setText(f"将寝室里的「{account['member_name']}」改为「{local_profile['name']}」，并使用本机头像？"
                       "\n所有室友都能看到新昵称和头像。个人记忆和任务进度不会同步。")
        dialog.setStandardButtons(QMessageBox.Yes | QMessageBox.Cancel)
        dialog.setDefaultButton(QMessageBox.Cancel)
        dialog.button(QMessageBox.Yes).setText("同步昵称和头像")
        dialog.button(QMessageBox.Cancel).setText("取消")
        if dialog.exec() != QMessageBox.Yes or closing["value"]:
            return
        if active["job"]:
            status.setText("正在同步设备状态，请稍后重试。")
            return
        def saved(_):
            account["member_name"] = local_profile["name"]
            apply_profile.hide()
            window.window().setWindowTitle("宿伴 Soulband · " + account["member_name"] + "的寝室")
            status.setText("已同步昵称和头像")
        run(lambda: request("/profile", local_profile, "PUT"), saved)
    apply_profile.clicked.connect(use_profile)

    def pair():
        if active['job'] or account:return
        import ipaddress
        import socket
        from urllib.parse import urlparse
        value=host.text().strip();invite=None
        if value.startswith('soulband:'):
            try:invite=lan_trust.parse(value)
            except ValueError as exc:
                status.setText(str(exc));return
            incoming['invite']=invite;host.setText(invite['address'])
        elif incoming['invite'] and value==incoming['invite']['address']:
            invite=incoming['invite']
        else:incoming['invite']=None
        if invite and invite.get('code'):
            if invite['expires_at']<=time.time():status.setText('加入邀请已过期，请宿主重新复制加入邀请');return
            code.setText(invite['code'])
        base = (invite['address'] if invite else value).rstrip("/"); parsed = urlparse(base)
        if parsed.scheme not in ("https", "http") or not parsed.hostname or parsed.path or parsed.query or parsed.fragment or parsed.username:
            QMessageBox.warning(window, "地址无效", "请输入 http(s)://宿主地址:端口"); return
        if parsed.scheme == "http":
            try:
                addresses = [ipaddress.ip_address(v[4][0]) for v in socket.getaddrinfo(parsed.hostname, parsed.port or 80)]
                valid = all(a.is_private or a.is_loopback for a in addresses)
            except OSError:
                valid = False
            if not allow.isChecked() or not valid:
                QMessageBox.warning(window, "连接未授权", "HTTP 仅允许明确勾选后的局域网测试"); return
        entered = code.text().strip()
        if len(entered)!=10:
            status.setText('请粘贴宿主的加入邀请；手动连接时需填写 10 位成员登录码。');return
        collect_on_join = False
        confirm_certificate = invite and (trust['base'] != base or trust['pem'] != invite['ca'])
        if invite and (confirm_certificate or invite.get('code')):
            dialog=QMessageBox(window);dialog.setObjectName('trust-host-dialog')
            sampling_button = None
            dialog.setWindowTitle('确认加入寝室');dialog.setTextFormat(Qt.TextFormat.PlainText)
            fingerprint=invite['ca_sha256'].upper()
            fingerprint=' '.join(fingerprint[i:i+8] for i in range(0,len(fingerprint),8))
            if invite.get('code'):
                dialog.setText('加入这个宿主的寝室？\n'+base+'\n\n请确认邀请来自你的舍友。开启采集后，寝室成员可在概览看到这台电脑的输入空闲和锁屏状态。')
                dialog.setDetailedText('证书 SHA-256：\n'+fingerprint)
            else:dialog.setText('宿主：'+base+'\n\n证书 SHA-256：\n'+fingerprint+'\n\n请与宿主“设备联机”页面的指纹核对。只在本次连接中信任此证书，不修改系统证书。')
            dialog.setStandardButtons(QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.Cancel)
            join_button = dialog.button(QMessageBox.StandardButton.Yes)
            join_button.setObjectName("joinPrimary")
            dialog.setDefaultButton(QMessageBox.StandardButton.Cancel)
            join_button.setText('仅加入' if invite.get('code') else '核对一致，继续')
            if invite.get('code'):
                sampling_button = dialog.addButton('加入并开启电脑采集', QMessageBox.ButtonRole.AcceptRole)
            dialog.button(QMessageBox.StandardButton.Cancel).setText('取消')
            dialog.exec()
            selected_button = dialog.clickedButton()
            collect_on_join = sampling_button is not None and selected_button is sampling_button
            if selected_button is not join_button and not collect_on_join:
                return
            if confirm_certificate:
                configure_web(invite['ca']);trust.update(base=base,pem=invite['ca'],bases=invite.get('addresses',[base]))
        candidates=invite.get('addresses',[base]) if invite else [base]
        def perform():
            selected=base;failures=[]
            if invite and invite.get('code'):
                for target in candidates:
                    active['address']=target
                    try:
                        with httpx.Client(timeout=3,trust_env=False,verify=connection_context(target)) as probe:
                            health=probe.get(target+'/api/health');health.raise_for_status()
                            if health.json().get('app')!='soulband-demo':raise RuntimeError('该地址不是宿伴宿主')
                        selected=target;break
                    except (httpx.HTTPError,ValueError,RuntimeError) as exc:failures.append(exc)
                else:
                    tls=next((e for e in failures if lan_trust.tls_failure(e)),None)
                    if tls:raise tls
                    raise RuntimeError('邀请中的地址均无法连接，请确认同一 Wi-Fi 或热点、宿主联机已开启，并允许 Windows 专用网络访问。')
            active['address']=selected
            with httpx.Client(timeout=10, trust_env=False, verify=connection_context(selected)) as client:
                response = client.post(selected + "/api/access/redeem", json={"code": entered, "platform": "pc"})
                if not response.is_success: raise RuntimeError(response.json().get("detail", "配对失败"))
                return {**response.json(), "base": selected}
        status.setText('正在连接宿主…')
        copy_error.hide()
        run(perform, lambda value: paired(value, collect_on_join))
    connect.clicked.connect(pair)

    def tick():
        if closing["value"] or not account or active["job"]: return
        active["sample_requested"] = False
        sensing_enabled = collect.isChecked()
        def perform():
            if sensing_enabled:
                try:
                    sample = WindowsSampler().sample()
                except OSError as exc:
                    raise RuntimeError(f"读取这台电脑状态失败：{exc}") from exc
                account["sequence"] += 1
                account["was_collecting"] = True
                result = request("/pc/heartbeat", {**sample, "sequence": account["sequence"], "sampled_at": time.time()})
                if not result.get("accepted"):
                    raise RuntimeError("宿主未接收本次采样，正在等待下一次采样")
            elif account.get("was_collecting"):
                account["sequence"] += 1
                request("/pc/pause", {"sequence": account["sequence"]})
                account.pop("was_collecting", None)
            return request("/state")
        def received(state):
            if closing["value"]:
                return
            if getattr(window, "companion_sync", None):
                window.companion_sync(account["member_id"], state["identity"].get("companion"))
            copy_error.hide()
            if collect.isChecked() == sensing_enabled:
                status.setText("已连接 · " + account["member_name"] + (" · 宿主已收到这台电脑的采样" if sensing_enabled else " · 本机采集已关闭"))
            for reminder in state["reminders"]:
                if "pc" not in reminder["devices"] or reminder["read"] or reminder["id"] in seen: continue
                seen.add(reminder["id"])
                if closing["value"]:
                    return
                if getattr(window, "companion_notify", None):
                    window.companion_notify(reminder)
                else:
                    tray.showMessage("宿伴 · 舍友留言" if reminder.get("kind") == "peer_message" else "宿伴 · 公约提醒", reminder["message"], QSystemTrayIcon.Information, 10000)
                # Receipt means this client received the record, not that Windows displayed it.
                with httpx.Client(timeout=2, trust_env=False, verify=connection_context(account["base"])) as client:
                    try: client.post(account["base"] + "/api/reminders/" + reminder["id"] + "/delivered", json={"device": "pc"}, headers={"Authorization": "Bearer " + account["token"]})
                    except httpx.HTTPError: pass
        run(perform, received)

    def collection_changed(enabled):
        if not account or closing["value"]:
            return
        status.setText("已连接 · " + account["member_name"] + (" · 正在上报这台电脑的采样" if enabled else " · 正在暂停这台电脑的采集"))
        active["sample_requested"] = True
        tick()

    collect.toggled.connect(collection_changed)
    timer = QTimer(window); timer.timeout.connect(tick); timer.start(POLL_SECONDS * 1000)
    tray.activated.connect(lambda _: window.window().showNormal())
    if args.smoke_test:
        allow.setChecked(True); code.setText(args.code); collect.setChecked(True)
        QTimer.singleShot(0, pair)
        def capture():
            def verify(value):
                if value != account.get("member_id") or not value:
                    print("Paired client failed to render its authorized identity", flush=True); app.exit(1); return
                target = Path(__file__).resolve().parent / "screenshots/release-0.4/windows-member.png"
                target.parent.mkdir(parents=True, exist_ok=True); window.grab().save(str(target))
                print("Authorized Windows member UI rendered:", target, flush=True); app.exit(0)
            web.page().runJavaScript("typeof ui !== 'undefined' && ui.state ? ui.state.identity.member_id : ''", verify)
        QTimer.singleShot(15000, capture)
        QTimer.singleShot(30000, lambda: app.exit(1))
    def shutdown():
        if closing["value"]: return
        closing["value"] = True
        timer.stop(); collect.setChecked(False)
        if active["job"]: active["job"].wait(15000)
        if account:
            try:
                account["sequence"] += 1
                request("/pc/pause", {"sequence": account["sequence"]})
                if embedded: request("/access/logout", {})
            except Exception:
                pass  # Expiry still marks an unreachable peer unknown.
        tray.hide()
    window.shutdown_member = shutdown
    window.member_controls = {"host": host, "code": code, "connect": connect, "collect": collect,
                              "apply_profile":apply_profile,"paste":paste,"copy_error":copy_error,"diagnostics":diagnostics,
                              "status": status, "web": web, "account": account, "timer": timer, "connection_context": connection_context}
    return window


def main():
    import argparse, os
    parser = argparse.ArgumentParser()
    parser.add_argument("--smoke-test", action="store_true")
    parser.add_argument("--host", default="http://127.0.0.1:8765")
    parser.add_argument("--code", default="")
    args = parser.parse_args()
    if args.smoke_test:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--disable-gpu")
    prepare_qt_runtime()
    from PySide6.QtWidgets import QApplication
    app = QApplication(sys.argv)
    window = create_member_widget(args.host, args.code, smoke_test=args.smoke_test)
    window.show()
    result = app.exec()
    window.shutdown_member()
    return result



if __name__ == "__main__":
    raise SystemExit(main())
