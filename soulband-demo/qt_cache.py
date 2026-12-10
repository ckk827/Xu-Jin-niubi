"""Qt host cache routing and a host-window-only native folder chooser."""
import cache_settings


def attach_chooser(view, parent, member_mode=None):
    from PySide6.QtCore import QObject, Slot, QFile, QIODevice
    from PySide6.QtWebChannel import QWebChannel
    from PySide6.QtWebEngineCore import QWebEngineScript
    from PySide6.QtWidgets import QFileDialog
    class FolderChooser(QObject):
        @Slot(str, result=bool)
        def copyText(self, value):
            from PySide6.QtWidgets import QApplication
            QApplication.clipboard().setText(value)
            return True

        @Slot(result=str)
        def choose(self):
            return QFileDialog.getExistingDirectory(parent, "选择宿伴缓存目录", str(cache_settings.root()),
                QFileDialog.Option.ShowDirsOnly | QFileDialog.Option.DontUseNativeDialog)
    channel = QWebChannel(view.page())
    chooser = FolderChooser(channel)
    channel.registerObject("cacheChooser", chooser)
    if member_mode is not None: channel.registerObject("memberMode", member_mode)
    view.page().setWebChannel(channel)
    # HTTP pages cannot load qrc scripts under ordinary origin rules. Inject the
    # Qt-provided bridge before page scripts instead of relaxing browser security.
    source = QFile(":/qtwebchannel/qwebchannel.js")
    if not source.open(QIODevice.OpenModeFlag.ReadOnly):
        raise RuntimeError("Qt 运行库缺少文件夹选择所需的 WebChannel 脚本")
    script = QWebEngineScript()
    script.setName("Soulband cache chooser bridge")
    script.setInjectionPoint(QWebEngineScript.DocumentCreation)
    script.setWorldId(QWebEngineScript.MainWorld)
    script.setSourceCode(bytes(source.readAll()).decode("utf-8"))
    source.close()
    view.page().scripts().insert(script)
    view._cache_channel = channel
    view._cache_chooser = chooser


def configure(profile, role):
    folder = cache_settings.root() / "webengine" / role
    profile.setCachePath(str(folder / "cache"))
    profile.setPersistentStoragePath(str(folder / "profile"))
