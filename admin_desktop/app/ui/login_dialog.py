"""Login Dialog with Supabase Official Sign-In & instant ₹0 Offline Demo Mode."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFrame,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
)

from app.db.models import UserSession
from app.services.auth_service import AuthService, DEMO_USERS
from app.ui.components.icons import get_crest_pixmap


class LoginDialog(QDialog):
    def __init__(self, auth_service: AuthService, parent=None, expected_pin: str = "") -> None:
        super().__init__(parent)
        self.auth_service = auth_service
        self.expected_pin = expected_pin.strip()
        self.session: UserSession | None = None
        self.setWindowTitle("Mazi Grampanchayat — Official Login")
        self.setFixedWidth(430)

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 24, 24, 24)
        root.setSpacing(14)

        crest = QLabel()
        crest.setAlignment(Qt.AlignmentFlag.AlignCenter)
        crest.setPixmap(get_crest_pixmap(68))
        root.addWidget(crest)

        title = QLabel("Mazi Grampanchayat Admin")
        title.setStyleSheet("font-size: 20px; font-weight: 700; color: #065F46;")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        sub = QLabel("Awasari Khurd Digital Gram Panchayat Portal")
        sub.setStyleSheet("font-size: 12px; color: #64748B;")
        sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        root.addWidget(title)
        root.addWidget(sub)

        # Offline Demo Box (Primary ₹0 quick launch)
        demo_card = QFrame()
        demo_card.setObjectName("Card")
        demo_lay = QVBoxLayout(demo_card)
        demo_lay.setContentsMargins(16, 14, 16, 14)
        demo_lay.setSpacing(10)

        demo_hdr = QLabel("⚡ Instant Offline Demo Mode (₹0 • No Credentials Needed)")
        demo_hdr.setStyleSheet("font-size: 13px; font-weight: 700; color: #15803D;")
        self.role_combo = QComboBox()
        for label in DEMO_USERS:
            self.role_combo.addItem(label)

        self.pin_in = QLineEdit()
        self.pin_in.setPlaceholderText("Enter Office Staff PIN")
        self.pin_in.setEchoMode(QLineEdit.EchoMode.Password)
        self.pin_lbl = QLabel("🔒 Office Security PIN:")
        self.pin_lbl.setStyleSheet("font-size: 11.5px; font-weight: 600; color: #334155;")

        demo_btn = QPushButton("Enter Offline Demo Mode →")
        demo_btn.setObjectName("PrimaryBtn")
        demo_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        demo_btn.clicked.connect(self._enter_demo)

        demo_lay.addWidget(demo_hdr)
        demo_lay.addWidget(self.role_combo)
        if self.expected_pin:
            demo_lay.addWidget(self.pin_lbl)
            demo_lay.addWidget(self.pin_in)
        demo_lay.addWidget(demo_btn)
        root.addWidget(demo_card)

        # Cloud Supabase Auth Box
        cloud_card = QFrame()
        cloud_card.setObjectName("Card")
        cloud_lay = QVBoxLayout(cloud_card)
        cloud_lay.setContentsMargins(16, 14, 16, 14)
        cloud_lay.setSpacing(8)

        cloud_hdr = QLabel("☁️ Supabase Official Sign-In (Optional)")
        cloud_hdr.setStyleSheet("font-size: 12.5px; font-weight: 700; color: #334155;")
        self.email_in = QLineEdit()
        self.email_in.setPlaceholderText("Official email (e.g. sarpanch@awasari.in)")
        self.pass_in = QLineEdit()
        self.pass_in.setPlaceholderText("Password")
        self.pass_in.setEchoMode(QLineEdit.EchoMode.Password)

        cloud_btn = QPushButton("Sign In with Supabase")
        cloud_btn.setObjectName("SecondaryBtn")
        cloud_btn.clicked.connect(self._enter_cloud)

        cloud_lay.addWidget(cloud_hdr)
        cloud_lay.addWidget(self.email_in)
        cloud_lay.addWidget(self.pass_in)
        cloud_lay.addWidget(cloud_btn)
        root.addWidget(cloud_card)

    def _enter_demo(self) -> None:
        if self.expected_pin and self.pin_in.text().strip() != self.expected_pin:
            QMessageBox.warning(self, "Invalid Office PIN", "Incorrect Office Security PIN. Please try again.")
            self.pin_in.clear()
            self.pin_in.setFocus()
            return
        self.session = self.auth_service.login_offline_demo(self.role_combo.currentText())
        self.accept()

    def _enter_cloud(self) -> None:
        email = self.email_in.text().strip()
        pwd = self.pass_in.text()
        if not email or not pwd:
            QMessageBox.warning(self, "Missing Credentials", "Please enter both email and password, or use Offline Demo Mode.")
            return
        try:
            self.session = self.auth_service.login_supabase(email, pwd)
            self.accept()
        except Exception as exc:
            QMessageBox.warning(self, "Sign-In Failed", str(exc))
