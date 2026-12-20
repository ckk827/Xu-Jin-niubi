"""Exercise the real Qt progress, input gate, wordmark and handoff."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from qt_runtime import prepare_qt_runtime
prepare_qt_runtime()
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QStackedWidget, QStackedLayout, QWidget
from PySide6.QtTest import QTest
from startup_intro import StartupIntro

app = QApplication([])
stack = QStackedWidget()
gate, page = StartupIntro(), QWidget()
stack.addWidget(gate)
stack.addWidget(page)
stack.layout().setStackingMode(QStackedLayout.StackAll)
gate.finished.connect(lambda: gate.reveal_page(stack, page))
stack.show()
stack.activateWindow()
gate.page_progress(100)
QTest.qWait(1100)
assert gate.progress == 90
QTest.keyClick(gate, Qt.Key_Space)
assert not gate.clock.isValid() and not gate.skipped
gate.page_ready()
QTest.qWait(350)
assert gate.progress == 100 and not gate.clock.isValid()
assert "按任意键" in gate.accessibleName()
QTest.keyClick(gate, Qt.Key_A)
QTest.qWait(200)
assert gate.clock.isValid() and 0 < gate.ms < gate.duration
for _ in range(80):
    if stack.currentWidget() is page:
        break
    QTest.qWait(100)
assert gate.ms >= gate.duration and stack.currentWidget() is page
print("Qt intro gate OK")
