import sys
import os
from PyQt5.QtWidgets import QApplication, QSystemTrayIcon, QMenu, QWidget, QHBoxLayout, QPushButton
from PyQt5.QtGui import QIcon, QPainter
from PyQt5.QtCore import QObject, pyqtSignal
from PyQt5.QtCore import Qt, QRect, QPoint
from PyQt5.QtGui import QPainter, QColor

from pynput import keyboard


class HotkeyBridge(QObject):
    trigger = pyqtSignal()

class Screenshot(QWidget):
    hotkey_bridge = None
    hotkey_listener = None
    tray = None
    overlay = None

    def __init__(self):
        super().__init__()
        self.initialize_hotkey_bridge()
        self.initialize_tray()

    def initialize_hotkey_bridge(self):
        self.hotkey_bridge = HotkeyBridge()
        self.hotkey_bridge.trigger.connect(self.take_screenshot)

        self.hotkey_listener = keyboard.GlobalHotKeys({
            '<cmd>+<shift>+i': self.on_screenshot_hotkey
        })
        self.hotkey_listener.start()

    def initialize_tray(self):
        base_dir = os.path.dirname(os.path.dirname(__file__))

        possible_icons = [
            os.path.join(base_dir, "icon.jpeg"),
            os.path.join(os.path.dirname(__file__), "icon.jpeg"),
            os.path.join(os.path.dirname(__file__), "icon.png")
        ]

        icon = None
        for path in possible_icons:
            if os.path.exists(path):
                icon = QIcon(path)
                if not icon.isNull():
                    icon_path = path
                    print(f"成功加载图标: {icon_path}")
                    break

        if icon is None or icon.isNull():
            print(f"警告: 无法加载任何图标文件")
            icon = QIcon()

        self.tray = QSystemTrayIcon(icon, self)
        menu = QMenu()
        menu.addAction("截图", self.take_screenshot)
        menu.addAction("退出", self.quit)
        self.tray.setContextMenu(menu)
        self.tray.show()

        if not QSystemTrayIcon.isSystemTrayAvailable():
            print("警告: 系统托盘不可用")

    def on_screenshot_hotkey(self):
        self.hotkey_bridge.trigger.emit()

    def take_screenshot(self):
        print("Screenshot taken")
        screen = QApplication.primaryScreen()
        pixmap = screen.grabWindow(0)
        self.overlay = ScreenshotOverlay(pixmap)
        self.overlay.show()

    def quit(self):
        self.hotkey_listener.stop()
        if self.tray:
            self.tray.hide()
        QApplication.quit()

class ScreenshotOverlay(QWidget):
    def __init__(self, pixmap):
        super().__init__()

        self.original_pixmap = pixmap

        self.screen = QApplication.primaryScreen()
        self.screen_geometry = self.screen.geometry()

        preview = pixmap
        if preview.devicePixelRatio() != 1:
            preview = preview.scaled(self.screen_geometry.size(), Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
            preview.setDevicePixelRatio(1)
        else:
            preview.setDevicePixelRatio(1)
        self.pixmap = preview

        self.scale_x = self.original_pixmap.width() / self.pixmap.width()
        self.scale_y = self.original_pixmap.height() / self.pixmap.height()

        self.selected = False
        self.start_point = QPoint()
        self.end_point = QPoint()
        self.toolbar = None

        self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground)

        self.setGeometry(self.screen_geometry)

        self.show()
        self.raise_()
        self.activateWindow()

    def paintEvent(self, event):
        if not self.pixmap:
            return
        painter = QPainter(self)

        painter.setRenderHint(QPainter.SmoothPixmapTransform, True)
        painter.drawPixmap(self.rect(), self.pixmap)
        painter.fillRect(self.rect(), QColor(0, 0, 0, 100))

        if not self.start_point or not self.end_point:
            return

        selection_rect = QRect(self.start_point, self.end_point).normalized()
        painter.drawPixmap(selection_rect, self.pixmap, selection_rect)
        painter.setPen(Qt.green)
        painter.drawRect(selection_rect)

    def mousePressEvent(self, event):
        self.start_point = event.pos()
        # self.end_point = event.pos()
        self.selected = True
        self.update()

    def mouseMoveEvent(self, event):
        if not self.selected:
            return
        self.end_point = event.pos()
        self.update()

    def mouseReleaseEvent(self, event):
        self.selected = False
        self.end_point = event.pos()
        self.update()

        self.show_toolbar()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.close()
        elif event.key() in (Qt.Key_Return, Qt.Key_Enter):
            rect = QRect(self.start_point, self.end_point).normalized()

            scaled_rect = QRect(
                int(rect.x() * self.scale_x),
                int(rect.y() * self.scale_y),
                int(rect.width() * self.scale_x),
                int(rect.height() * self.scale_y)
            )
            shot = self.original_pixmap.copy(scaled_rect)

            shot.save("screenshot.png", "PNG")
            self.close()

    def show_toolbar(self):
        if self.toolbar is None:
            self.toolbar = ScreenshotToolbar(self)

        selection_rect = QRect(self.start_point, self.end_point).normalized()
        center_x = selection_rect.center().x()
        bottom_y = selection_rect.bottom()

        screen = QApplication.primaryScreen()
        screen_height = screen.geometry().height()

        self.toolbar.adjustSize()
        toolbar_width = self.toolbar.width()
        toolbar_height = self.toolbar.height()

        toolbar_x = center_x - toolbar_width // 2

        if toolbar_x < 0:
            toolbar_x = 10
        elif toolbar_x + toolbar_width > screen.geometry().width():
            toolbar_x = screen.geometry().width() - toolbar_width - 10

        margin = 5
        needed_space = toolbar_height + margin

        if bottom_y + needed_space < screen_height:
            toolbar_y = bottom_y + margin
        else:
            toolbar_y = selection_rect.top() - toolbar_height - margin

        self.toolbar.move(toolbar_x, toolbar_y)
        self.toolbar.show()
        self.toolbar.raise_()

class ScreenshotToolbar(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)

        self.setWindowFlags(Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(3, 2, 3, 2)
        layout.setSpacing(1)

        for text in ["保存", "复制", "取消"]:
            btn = QPushButton(text)
            btn.setFixedSize(42, 24)
            layout.addWidget(btn)

        self.setStyleSheet("""
            QWidget {
                background-color: rgb(255, 255, 255);
                border: 1px solid rgb(180, 180, 180);
                border-radius: 3px;
            }
            QPushButton {
                color: rgb(50, 50, 50);
                background-color: transparent;
                border: 1px solid transparent;
                border-radius: 2px;
                font-size: 12px;
                font-weight: normal;
            }
            QPushButton:hover {
                background-color: rgb(100, 150, 255);
                color: white;
                border: 1px solid rgb(80, 130, 235);
            }
            QPushButton:pressed {
                background-color: rgb(80, 130, 235);
                color: white;
            }
        """)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    screenshot_app = Screenshot()
    sys.exit(app.exec_())
