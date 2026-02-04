from PySide6.QtWidgets import QWidget, QVBoxLayout, QLabel, QPushButton, QHBoxLayout
from PySide6.QtCore import Qt


class MyInfoPage(QWidget):
    def __init__(self, user_data=None, on_logout=None, on_menu=None, on_settings=None, on_close=None):
        super().__init__()
        self.on_logout = on_logout

        # ✅ 让 stylesheet 背景生效
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setObjectName("Page")

        # 默认数据（未登录）
        self.user_data = user_data or {
            "username": " ",
            "email": " ",
            "telephone": " ",
            "school": " ",
            "password": " "
        }

        # ✅ 页面级样式（即使你没做全局 theme，这里也能保证一致）
        self.setStyleSheet("""
            QWidget#Page {
                background: qlineargradient(x1:0,y1:0,x2:0,y2:1,
                    stop:0 #FFF6E8,
                    stop:0.45 #FBE7CF,
                    stop:0.85 #F6D5A8,
                    stop:1 #F3C98D
                );
            }
            QWidget#InfoCard {
                background: rgba(255,255,255,0.72);
                border: 1px solid rgba(0,0,0,0.06);
                border-radius: 18px;
            }
            QLabel#Title {
                color: rgba(0,0,0,0.82);
                font-size: 28px;
                font-weight: 800;
            }
            QLabel#FieldLabel {
                color: rgba(0,0,0,0.55);
                font-size: 14px;
                font-weight: 600;
            }
            QLabel#FieldValue {
                color: rgba(0,0,0,0.78);
                font-size: 16px;
                font-weight: 700;
            }
            QPushButton#EditBtn {
                background: rgba(243,154,45,0.20);
                color: rgba(0,0,0,0.76);
                border: 1px solid rgba(243,154,45,0.35);
                border-radius: 12px;
                padding: 6px 12px;
                font-weight: 700;
            }
            QPushButton#EditBtn:hover {
                background: rgba(243,154,45,0.32);
            }
            QPushButton#LogoutBtn {
                background: rgba(255,255,255,0.75);
                color: rgba(0,0,0,0.75);
                border: 1px solid rgba(0,0,0,0.10);
                border-radius: 16px;
                padding: 12px;
                font-size: 18px;
                font-weight: 800;
            }
            QPushButton#LogoutBtn:hover {
                background: rgba(243,154,45,0.18);
                border: 1px solid rgba(243,154,45,0.35);
            }
        """)

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 20, 20, 20)
        root.setSpacing(16)

        # ===== 顶部 bar =====
        top = QHBoxLayout()
        self._add_top_btn(top, "≡", on_menu)
        top.addStretch()
        self._add_top_btn(top, "⚙", on_settings)
        self._add_top_btn(top, "✕", on_close)
        root.addLayout(top)

        # ===== Title =====
        title = QLabel("My Account")
        title.setObjectName("Title")
        root.addWidget(title, alignment=Qt.AlignLeft)

        # ===== 信息卡片 =====
        card = QWidget()
        card.setObjectName("InfoCard")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(16, 16, 16, 16)
        card_layout.setSpacing(14)

        # 保存 QLabel 引用，方便刷新
        self.lbl_username = QLabel(self.user_data["username"])
        self.lbl_email = QLabel(self.user_data["email"])
        self.lbl_telephone = QLabel(self.user_data["telephone"])
        self.lbl_school = QLabel(self.user_data["school"])
        self.lbl_password = QLabel("•" * len(self.user_data["password"]))

        card_layout.addLayout(self._make_row("Username", self.lbl_username, "Edit"))
        card_layout.addLayout(self._make_row("Email", self.lbl_email, "Edit"))
        card_layout.addLayout(self._make_row("Telephone", self.lbl_telephone, "Edit"))
        card_layout.addLayout(self._make_row("School", self.lbl_school, "Edit"))
        card_layout.addLayout(self._make_row("Password", self.lbl_password, "Change"))

        root.addWidget(card)
        root.addStretch()

        # ===== Logout 按钮 =====
        btn_logout = QPushButton("Log Out")
        btn_logout.setObjectName("LogoutBtn")
        btn_logout.setCursor(Qt.PointingHandCursor)
        btn_logout.clicked.connect(self._handle_logout)
        root.addWidget(btn_logout)

    # ===== 更新用户数据 =====
    def update_user_data(self, new_data):
        self.user_data = new_data
        self.lbl_username.setText(self.user_data.get("username", " "))
        self.lbl_email.setText(self.user_data.get("email", " "))
        self.lbl_telephone.setText(self.user_data.get("telephone", " "))
        self.lbl_school.setText(self.user_data.get("school", " "))
        self.lbl_password.setText("•" * len(self.user_data.get("password", "")))

    # ===== 信息行生成 =====
    def _make_row(self, label_text, val_label, btn_text):
        row = QHBoxLayout()
        row.setSpacing(12)

        lbl = QLabel(label_text)
        lbl.setObjectName("FieldLabel")

        val_label.setObjectName("FieldValue")

        row.addWidget(lbl, alignment=Qt.AlignLeft)
        row.addStretch()
        row.addWidget(val_label, alignment=Qt.AlignLeft)

        btn = QPushButton(btn_text)
        btn.setObjectName("EditBtn")
        btn.setCursor(Qt.PointingHandCursor)
        row.addWidget(btn, alignment=Qt.AlignRight)
        return row

    def _add_top_btn(self, layout, symbol, slot=None):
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
        layout.addWidget(b)

    def _handle_logout(self):
        print("Logging out...")
        if self.on_logout:
            self.on_logout()
