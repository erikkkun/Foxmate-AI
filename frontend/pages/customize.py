# frontend/pages/customize.py
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QComboBox
)
from PySide6.QtCore import Qt


class CustomizePage(QWidget):
    def __init__(self, on_menu=None, on_settings=None, on_close=None):
        super().__init__()

        # ✅ 关键：让 theme.py 里 QWidget#Page 的背景生效
        self.setObjectName("Page")
        self.setAttribute(Qt.WA_StyledBackground, True)

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 20, 20, 20)
        root.setSpacing(16)

        # ===== Top Bar =====
        top = QHBoxLayout()
        self._add_top_btn(top, "≡", on_menu)
        top.addStretch()
        self._add_top_btn(top, "⚙", on_settings)
        self._add_top_btn(top, "✕", on_close)
        root.addLayout(top)

        # ===== Title =====
        title = QLabel("Customize")
        title.setStyleSheet("color:#1C5B45; font-size:24px; font-weight:800;")
        root.addWidget(title, alignment=Qt.AlignHCenter)

        # ===== Daily Objective =====
        root.addLayout(self._make_input_row("Daily Objective", "min"))

        # ===== Break Every =====
        root.addLayout(self._make_input_row("Break Every", "min"))

        # ===== Rest Reminder =====
        row = QHBoxLayout()
        lbl = QLabel("Rest Reminder")
        lbl.setStyleSheet("color: rgba(0,0,0,0.82); font-size:16px; font-weight:600;")
        row.addWidget(lbl)
        row.addStretch()

        self.rest_toggle = QPushButton()
        self.rest_toggle.setCheckable(True)
        self.rest_toggle.setCursor(Qt.PointingHandCursor)
        self.rest_toggle.toggled.connect(self._toggle_rest)
        self._toggle_rest(False)
        row.addWidget(self.rest_toggle)

        root.addLayout(row)

        # ===== MBTI =====
        mbti_row = QHBoxLayout()
        mbti_lbl = QLabel("Your MBTI")
        mbti_lbl.setStyleSheet("color: rgba(0,0,0,0.82); font-size:16px; font-weight:600;")

        mbti_box = QComboBox()
        mbti_types = [
            "INTJ", "INTP", "ENTJ", "ENTP",
            "INFJ", "INFP", "ENFJ", "ENFP",
            "ISTJ", "ISFJ", "ESTJ", "ESFJ",
            "ISTP", "ISFP", "ESTP", "ESFP"
        ]
        mbti_box.addItems(mbti_types)

        mbti_row.addWidget(mbti_lbl)
        mbti_row.addStretch()
        mbti_row.addWidget(mbti_box)
        root.addLayout(mbti_row)

        # ===== Whitelist =====
        wl_row = QHBoxLayout()
        wl_lbl = QLabel("Your Personal Whitelist")
        wl_lbl.setStyleSheet("color: rgba(0,0,0,0.82); font-size:16px; font-weight:600;")

        self.wl_input = QLineEdit()
        self.wl_input.setPlaceholderText("Type URL and press Enter")
        self.wl_input.setMinimumWidth(220)
        self.wl_input.setStyleSheet("""
            QLineEdit {
                background: rgba(255,255,255,0.85);
                border: 1px solid rgba(0,0,0,0.14);
                border-radius: 12px;
                padding: 8px 10px;
                color: rgba(0,0,0,0.82);
            }
        """)
        self.wl_input.returnPressed.connect(self._add_whitelist_item)

        wl_row.addWidget(wl_lbl)
        wl_row.addStretch()
        wl_row.addWidget(self.wl_input)
        root.addLayout(wl_row)

        # 动态 whitelist 容器
        self.wl_container = QVBoxLayout()
        self.wl_container.setSpacing(8)
        root.addLayout(self.wl_container)

        root.addStretch()

    # ---- Helpers ----
    def _make_input_row(self, label_text, unit):
        row = QHBoxLayout()

        lbl = QLabel(label_text)
        lbl.setStyleSheet("color: rgba(0,0,0,0.82); font-size:16px; font-weight:600;")

        inp = QLineEdit()
        inp.setFixedWidth(80)
        inp.setAlignment(Qt.AlignCenter)
        inp.setStyleSheet("""
            QLineEdit {
                background: rgba(255,255,255,0.85);
                border: 1px solid rgba(0,0,0,0.14);
                border-radius: 12px;
                padding: 6px 8px;
                color: rgba(0,0,0,0.82);
            }
        """)

        unit_lbl = QLabel(unit)
        unit_lbl.setStyleSheet("color: rgba(0,0,0,0.62); font-size:15px; font-weight:600;")

        row.addWidget(lbl)
        row.addStretch()
        row.addWidget(inp)
        row.addSpacing(6)
        row.addWidget(unit_lbl)
        return row

    def _add_top_btn(self, layout, symbol, slot=None):
        b = QPushButton(symbol)
        b.setFixedSize(40, 40)
        b.setCursor(Qt.PointingHandCursor)
        b.setStyleSheet("""
            QPushButton {
                color: rgba(0,0,0,0.72);
                font-size: 20px;
                border: none;
                background: rgba(255,255,255,0.60);
                border-radius: 14px;
            }
            QPushButton:hover {
                background: rgba(243,154,45,0.16);
            }
        """)
        if slot:
            b.clicked.connect(slot)
        layout.addWidget(b)

    def _toggle_rest(self, checked):
        if checked:
            self.rest_toggle.setText("On")
            self.rest_toggle.setStyleSheet("""
                QPushButton {
                    background: rgba(52, 211, 153, 0.90);
                    color: white;
                    border: none;
                    border-radius: 14px;
                    padding: 8px 16px;
                    font-weight: 700;
                }
            """)
        else:
            self.rest_toggle.setText("Off")
            self.rest_toggle.setStyleSheet("""
                QPushButton {
                    background: rgba(0,0,0,0.16);
                    color: rgba(0,0,0,0.78);
                    border: none;
                    border-radius: 14px;
                    padding: 8px 16px;
                    font-weight: 700;
                }
            """)

    def _add_whitelist_item(self):
        text = self.wl_input.text().strip()
        if not text:
            return
        item = WhitelistItem(text, self.wl_container)
        self.wl_container.addWidget(item)
        self.wl_input.clear()


from PySide6.QtWidgets import QWidget, QHBoxLayout, QLabel, QPushButton


class WhitelistItem(QWidget):
    def __init__(self, text, parent_layout):
        super().__init__()
        self.parent_layout = parent_layout

        # ✅ 吃 theme 的 Page 背景，但自己保持透明
        self.setAttribute(Qt.WA_StyledBackground, True)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(10)

        self.label = QLabel(text)
        self.label.setStyleSheet("color: rgba(0,0,0,0.82); font-size:14px; font-weight:600;")
        layout.addWidget(self.label)

        layout.addStretch()

        btn = QPushButton("✕")
        btn.setFixedSize(26, 26)
        btn.setCursor(Qt.PointingHandCursor)
        btn.setStyleSheet("""
            QPushButton {
                color: white;
                font-size: 14px;
                border: none;
                border-radius: 13px;
                background: rgba(239, 68, 68, 0.95);
            }
            QPushButton:hover { background: rgba(185, 28, 28, 0.95); }
        """)
        btn.clicked.connect(self.remove_self)
        layout.addWidget(btn)

        # ✅ 给每条 whitelist 一个轻微的"胶囊卡片"感
        self.setStyleSheet("""
            QWidget {
                background: rgba(255,255,255,0.55);
                border: 1px solid rgba(0,0,0,0.08);
                border-radius: 14px;
            }
        """)

    def remove_self(self):
        self.setParent(None)
        self.deleteLater()
