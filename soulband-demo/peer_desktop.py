"""Windows member client: pair, collect this session and show native notifications."""
import ipaddress
import os
from urllib.parse import urlsplit
import json
import sys
import time
import ssl
from pathlib import Path
import httpx
import lan_trust
from sensing import POLL_SECONDS, WindowsSampler, VERSION
from qt_runtime import prepare_qt_runtime

ROOT = Path(__file__).resolve().parent
CA_FILE = ROOT / "ca.pem"
if not getattr(sys, "frozen", False):
    edition = os.getenv("SOULBAND_EDITION")
    CA_FILE = (ROOT / "data/editions" / edition / "tls/ca.pem"
               if edition in ("user", "developer") else ROOT / "data/tls/soulband-ca.crt")


def _dev_http_available():
    if getattr(sys, "frozen", False):
        return False
    if os.getenv("SOULBAND_EDITION", "").strip().lower() not in ("", "developer", "test"):
        return False
    database = os.getenv("SOULBAND_DB")
    if database:
        try:
            return not Path(database).resolve().is_relative_to((ROOT / "data/editions/user").resolve())
        except (OSError, ValueError):
            return False
    return True


def _check_transport(base, opted_in):
    url = urlsplit(base)
    if (not url.hostname or url.username is not None or url.path or url.query or url.fragment
            or url.port == 0 or "\\" in base or any(c.isspace() for c in base)):
        raise ValueError("地址无效")
    if url.scheme == "https":
        return
    if url.scheme == "http" and opted_in and _dev_http_available():
        # Avoid resolving a DNS name again between validation and credential submission.
        ip = ipaddress.ip_address(url.hostname)
        if (ip.is_loopback or ip.is_link_local or any(ip in net for net in _LAN_NETWORKS)):
            return
    raise ValueError("请使用 HTTPS；仅开发测试可勾选 HTTP 并填写局域网 IP")


_LAN_NETWORKS = tuple(map(ipaddress.ip_network, ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "fc00::/7")))


def _invitation_hint(exc):
    if exc.args == ("加入邀请已过期，请宿主重新复制加入邀请",):
        return "加入邀请已过期，请宿主重新复制加入邀请"
    return "加入邀请不完整或证书无效，请让宿主重新复制"


def _diagnostic_address(base):
    try:
        url = urlsplit(base)
        if url.scheme in ("https", "http") and url.hostname and "%" not in url.hostname:
            ip = ipaddress.ip_address(url.hostname)
            host = f"[{ip}]" if ip.version == 6 else str(ip)
            return f"{url.scheme}://{host}" + (f":{url.port}" if url.port else "")
    except ValueError:
        pass
    return "地址已隐藏"


_VERIFY_DETAILS = {
    2: "unable to get issuer certificate", 9: "certificate is not yet valid",
    10: "certificate has expired", 18: "self-signed certificate",
    19: "self-signed certificate in certificate chain",
    20: "unable to get local issuer certificate", 21: "unable to verify the first certificate",
    62: "hostname mismatch", 64: "IP address mismatch",
}


def _safe_diagnostic_detail(exc):
    try:
        tls = lan_trust.tls_failure(exc)
    except AttributeError:  # Some wrapped SSL errors lack verify_message.
        tls = None
    if tls:
        code = tls["verify_code"]
        if type(code) is not int or not 0 <= code <= 999:
            code = None
        # lan_trust maps reason to fixed Chinese messages. Never copy verify_message.
        tls = dict(reason=tls["reason"], verify_code=code,
                   verify_detail=_VERIFY_DETAILS.get(code, tls["reason"]))
        message = tls["reason"]
    elif isinstance(exc, httpx.HTTPStatusError):
        status = exc.response.status_code
        hint = {401: "登录码或会话无效，请重新配对", 403: "无权访问，请核对成员身份",
                422: "请检查填写内容", 429: "请求过于频繁，请稍后重试"}.get(status, "宿主未接受请求，请检查登录码和宿主状态")
        message = f"HTTP {status}，{hint}" if type(status) is int and 100 <= status <= 599 else hint
    elif isinstance(exc, httpx.TimeoutException):
        message = "连接超时，请检查网络并重试"
    elif isinstance(exc, OSError):
        message = "无法读取本机状态，请检查系统权限"
    else:
        message = "请确认设备在同一局域网、宿主已开启联机并允许防火墙访问"
    return {"error": message, "tls": tls}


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
    if embedded or not _dev_http_available():allow.hide()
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
            status.setText(_invitation_hint(exc) if value.startswith(lan_trust.PREFIX) else '请让宿主点击“复制加入邀请”，不是“复制地址”。');return
        incoming['invite']=invite;host.setText(invite['address']);code.setFocus()
        if invite.get('code'):
            code.setText(invite['code']);pair()
        else:
            manual.setChecked(True)
            status.setText('已导入旧版连接信息，请填写成员登录码；新版宿主可直接复制加入邀请。')
    paste.clicked.connect(paste_invitation)
    copy_error.clicked.connect(lambda:app.clipboard().setText(json.dumps(diagnostics,ensure_ascii=False,indent=2)))

    def connection_context(base):
        _check_transport(base, active.get("http_opt_in", False))
        return lan_trust.context(trust["pem"]) if trust["base"]==base or base in trust['bases'] else tls_context()

    class Worker(QThread):
        finished_data = Signal(object)
        failed = Signal(object)
        def __init__(self, task):
            super().__init__(window); self.task = task
        def run(self):
            try: self.finished_data.emit(self.task())
            except Exception as exc:
                self.failed.emit(_safe_diagnostic_detail(exc))

    def run(task, done):
        if active["job"]:
            return
        worker = Worker(task); active["job"] = worker
        connect.setEnabled(False)
        worker.finished_data.connect(done)
        def failed(value):
            diagnostics.clear()
            base = active['address'] or account.get('base') or ''
            diagnostics.update(revision=lan_trust.CONNECTION_REVISION, address=_diagnostic_address(base), **value)
            confirmed=bool(trust['pem']) and base in [trust['base'],*trust['bases']]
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
            response.raise_for_status()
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
        script.setSourceCode("if (location.origin === new URL(" + json.dumps(account["base"]) + ").origin) { sessionStorage.setItem('soulband-token'," + json.dumps(account["token"]) + ");localStorage.setItem('soulband-member'," + json.dumps(account["member_id"]) + "); }")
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
        value=host.text().strip();invite=None
        if value.startswith('soulband:'):
            try:invite=lan_trust.parse(value)
            except ValueError as exc:
                status.setText(_invitation_hint(exc));return
            incoming['invite']=invite;host.setText(invite['address'])
        elif incoming['invite'] and value==incoming['invite']['address']:
            invite=incoming['invite']
        else:incoming['invite']=None
        if invite and invite.get('code'):
            if invite['expires_at']<=time.time():status.setText('加入邀请已过期，请宿主重新复制加入邀请');return
            code.setText(invite['code'])
        base = (invite['address'] if invite else value).rstrip("/")
        active["http_opt_in"] = allow.isChecked()
        try:
            _check_transport(base, active["http_opt_in"])
        except ValueError:
            QMessageBox.warning(window, "连接未授权", "请填写有效的 HTTPS 宿主地址；仅开发测试可勾选 HTTP 并填写局域网 IP")
            return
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
                response.raise_for_status()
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
                    raise OSError("读取这台电脑状态失败") from exc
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
        allow.setChecked(_dev_http_available()); code.setText(args.code); collect.setChecked(True)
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
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--smoke-test", action="store_true")
    parser.add_argument("--host", default="http://127.0.0.1:8765" if _dev_http_available() else "https://")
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
