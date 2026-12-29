"""Offline PyQt waveform viewer; run directly from the repository root."""
import sys
from pathlib import Path
from PyQt5.QtCore import Qt, QPointF
from PyQt5.QtGui import QColor, QPainter, QPen, QPolygonF, QFont
from PyQt5.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                             QPushButton, QSlider, QFileDialog, QMessageBox, QComboBox)
from analyzer import parse, demo, uart, spi, i2c

COLORS = ["#4DE0B6", "#77B9FF", "#F5C361", "#C6A1FF"]


class Trace(QWidget):
    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#101C2E"))
        painter.setFont(QFont("Monospace", 10))
        left, width = 86, self.width() - 116
        height = (self.height() - 85) / 4
        scale = width / self.span
        for k in range(9):
            x = left + int(k * width / 8)
            painter.setPen(QColor("#28384E"))
            painter.drawLine(x, 38, x, self.height() - 30)
            painter.setPen(QColor("#A5B6CF"))
            t = self.offset + self.span * k / 8 - (self.trigger or 0)
            painter.drawText(x - 21, 24, f"{t * 1e6 / self.rate:.0f}")
        painter.drawText(16, 24, "µs")
        for bit, color in enumerate(COLORS):
            y = int(65 + height * bit)
            painter.setPen(QColor(color))
            painter.drawText(20, int(y + height * .32), f"CH{bit}")
            points = QPolygonF()
            prev = None
            for j, val in enumerate(self.data[self.offset:self.offset+self.span]):
                x = left + scale * j
                level = y + (1 - ((val >> bit) & 1)) * height * .56
                if prev != level:
                    if prev is not None:
                        points.append(QPointF(x, prev))
                    points.append(QPointF(x, level))
                    prev = level
            points.append(QPointF(left + width, prev))
            painter.setPen(QPen(QColor(color), 2))
            painter.drawPolyline(points)
        if self.trigger is not None and self.offset <= self.trigger < self.offset + self.span:
            x = int(left + (self.trigger - self.offset) * scale)
            painter.setPen(QPen(QColor("#FF7987"), 2, Qt.DashLine))
            painter.drawLine(x, 36, x, self.height()-16)
        painter.end()


class Viewer(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("F103 | Logic analyzer")
        self.resize(1024, 520)
        self.setMinimumSize(780, 400)
        self.setStyleSheet("""
            QWidget {background:#101C2E;color:#DAE7F5;font:14px 'DejaVu Sans'}
            QPushButton, QComboBox {background:#223854;padding:7px;border-radius:4px}
            QPushButton:hover {background:#315174}
            QComboBox QAbstractItemView {color:#DAE7F5;background:#223854;selection-background-color:#355676}
        """)
        box = QVBoxLayout(self)
        box.setContentsMargins(18, 16, 18, 14)
        row = QHBoxLayout()
        box.addLayout(row)
        self.info = QLabel()
        row.addWidget(self.info, 1)
        btn = QPushButton("Open .la")
        btn.clicked.connect(self.open_file)
        row.addWidget(btn)
        self.mode = QComboBox()
        self.mode.addItems(["UART 9600", "SPI mode 0", "I²C", "Raw"])
        row.addWidget(self.mode)
        self.zoom = QComboBox()
        self.zoom.addItems(["1×", "2×", "4×", "8×", "16×"])
        self.zoom.setCurrentIndex(2)
        row.addWidget(self.zoom)
        self.wave = Trace()
        box.addWidget(self.wave, 1)
        self.slider = QSlider(Qt.Horizontal)
        box.addWidget(self.slider)
        self.labels = QLabel()
        self.labels.setMinimumWidth(0)
        self.labels.setTextInteractionFlags(Qt.TextSelectableByMouse)
        box.addWidget(self.labels)
        self.load(demo(), "DEMO  /  synthetic UART")
        for signal in (self.slider.valueChanged, self.mode.currentIndexChanged,
                       self.zoom.currentIndexChanged):
            signal.connect(self.refresh)

    def open_file(self):
        path, _ = QFileDialog.getOpenFileName(self, "Open capture", "", "Capture (*.la)")
        if path:
            try:
                self.load(Path(path).read_bytes(), Path(path).name)
            except (OSError, ValueError) as exc:
                QMessageBox.warning(self, "Cannot read capture", str(exc))

    def load(self, raw, name):
        w = self.wave
        w.data, w.rate, w.trigger = parse(raw)
        self.info.setTextFormat(Qt.PlainText)
        self.info.setText(f"{name[:30]}   /   {w.rate//1000} kSa/s   /   {len(w.data)} samples")
        self.slider.setValue(0)
        self.refresh()
        self.slider.setValue(max(0, (w.trigger or 0) - w.span//2))

    def refresh(self):
        w = self.wave
        w.span = len(w.data) >> self.zoom.currentIndex()
        self.slider.setRange(0, len(w.data) - w.span)
        w.offset = self.slider.value()
        dec = [uart(w.data, w.rate), spi(w.data), i2c(w.data), ()][self.mode.currentIndex()]
        try:
            hits = [f"#{i}  {s}" for i, s in dec if w.offset <= i < w.offset + w.span]
            msg = "     |     ".join(hits[:3]) or "No decoded events in view"
        except ValueError as exc:
            msg = str(exc)
        self.labels.setText(msg)
        w.update()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = Viewer()
    window.show()
    sys.exit(app.exec_())
