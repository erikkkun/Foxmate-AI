from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QComboBox, QCheckBox
)
from PySide6.QtCore import Qt


class ToggleSwitch(QCheckBox):
    """简单 Switch（用 QCheckBox indicator 伪装）"""
    def __init__(self):
        super().__init__()
        self.setTristate(False)
        self.setFixedSize(60, 28)

        # 暖色系：未开启灰、开启橙
        self.setStyleSheet("""
        QCheckBox::indicator {
            width: 54px;
            height: 28px;
            border-radius: 14px;
        }

        /* 轨道 */
        QCheckBox::indicator:unchecked {
            background: rgba(0,0,0,0.12);
            border: 1px solid rgba(0,0,0,0.10);
        }
        QCheckBox::indicator:checked {
            background: rgba(243, 154, 45, 0.95);
            border: 1px solid rgba(0,0,0,0.08);
        }

        /* 白色圆点（用 margin-left 模拟滑动） */
        QCheckBox::indicator:unchecked {
            background-color: white;
            margin-left: 0px;
        }
        QCheckBox::indicator:checked {
            background-color: white;
            margin-left: 26px;
        }
        """)


class TopBar(QHBoxLayout):
    def __init__(self, on_menu=None, on_settings=None, on_close=None):
        super().__init__()
        self.setContentsMargins(0, 0, 0, 0)
        self.setSpacing(10)

        def _make_btn(symbol, slot=None):
            b = QPushButton(symbol)
            b.setFixedSize(38, 38)
            b.setCursor(Qt.PointingHandCursor)
            b.setStyleSheet("""
                QPushButton {
                    color: rgba(0,0,0,0.78);
                    font-size: 20px;
                    border: none;
                    background: rgba(255,255,255,0.70);
                    border-radius: 12px;
                }
                QPushButton:hover {
                    background: rgba(243,154,45,0.18);
                }
            """)
            if slot:
                b.clicked.connect(slot)
            return b

        self.btn_menu = _make_btn("≡", on_menu)
        self.btn_settings = _make_btn("⚙", on_settings)
        self.btn_close = _make_btn("✕", on_close)

        self.addWidget(self.btn_menu)
        self.addStretch()
        self.addWidget(self.btn_settings)
        self.addWidget(self.btn_close)


class SettingsPage(QWidget):
    def __init__(self, on_menu=None, on_settings=None, on_close=None):
        super().__init__()

        # ✅ 让全局/本页 stylesheet 背景生效
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setObjectName("Page")  # 如果你做了全局 theme，会命中 QWidget#Page

        # ✅ 如果你还没做全局 theme，这里也能直接给页面背景
        self.setStyleSheet("""
            QWidget#Page {
                background: qlineargradient(x1:0,y1:0,x2:0,y2:1,
                    stop:0 #FFF6E8,
                    stop:0.45 #FBE7CF,
                    stop:0.85 #F6D5A8,
                    stop:1 #F3C98D
                );
            }
            QComboBox {
                background: rgba(255,255,255,0.78);
                border: 1px solid rgba(0,0,0,0.10);
                border-radius: 12px;
                padding: 6px 10px;
                color: rgba(0,0,0,0.78);
                min-width: 120px;
            }
            QComboBox::drop-down {
                border: none;
                width: 26px;
            }
            QComboBox QAbstractItemView {
                background: white;
                border: 1px solid rgba(0,0,0,0.15);
            }
        """)

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 20, 20, 20)
        root.setSpacing(16)

        # 顶部 bar
        top = TopBar(on_menu, on_settings, on_close)
        root.addLayout(top)

        # 标题（深色）
        title = QLabel("Settings")
        title.setStyleSheet("color: rgba(0,0,0,0.82); font-size:28px; font-weight:800;")
        root.addWidget(title)

        # ✅ 卡片容器（让内容像浅色卡片）
        card = QWidget()
        card.setObjectName("SettingsCard")
        card.setStyleSheet("""
            QWidget#SettingsCard {
                background: rgba(255,255,255,0.72);
                border: 1px solid rgba(0,0,0,0.06);
                border-radius: 18px;
            }
        """)
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(16, 16, 16, 16)
        card_layout.setSpacing(14)

        card_layout.addLayout(self._make_row("Dark Mode", ToggleSwitch()))
        card_layout.addLayout(self._make_row("Study Reminder", ToggleSwitch()))
        card_layout.addLayout(self._make_row("Mark Read", ToggleSwitch()))
        card_layout.addLayout(self._make_row("Notification", ToggleSwitch()))

        # Language
        lang_combo = QComboBox()
        lang_combo.addItems(["English", "中文", "日本語"])
        card_layout.addLayout(self._make_row("Language", lang_combo))

        # Task Cycle
        cycle_combo = QComboBox()
        cycle_combo.addItems(["Daily", "Weekly", "Monthly"])
        card_layout.addLayout(self._make_row("Task Cycle", cycle_combo))

        root.addWidget(card)
        root.addStretch()

    def _make_row(self, text, widget):
        row = QHBoxLayout()
        row.setSpacing(12)

        lbl = QLabel(text)
        lbl.setStyleSheet("color: rgba(0,0,0,0.75); font-size:16px; font-weight:600;")
        row.addWidget(lbl, alignment=Qt.AlignLeft)
        row.addStretch()
        row.addWidget(widget, alignment=Qt.AlignRight)
        return row
