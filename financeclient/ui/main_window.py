# client/ui/main_window.py
from api import client
from api.client import check_server
from ingestion.router import route_file
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
from PyQt6.QtCore import QDate, Qt, QThread, pyqtSignal
from PyQt6.QtWidgets import (
    QComboBox,
    QDateEdit,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QProgressDialog,
    QPushButton,
    QStatusBar,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QToolBar,
    QVBoxLayout,
    QWidget,
)
from visualization.charts import category_chart, timeline_chart


class ImportWorker(QThread):
    finished = pyqtSignal(object)
    error = pyqtSignal(str)

    def __init__(self, file_path):
        super().__init__()
        self.file_path = file_path

    def run(self):
        try:
            routed = route_file(self.file_path)
            if routed["error"]:
                self.error.emit(routed["error"])
                return
            result = client.ingest(routed["raw"], routed["source_type"])
            self.finished.emit(result)
        except Exception as e:
            self.error.emit(str(e))


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Personal Finance")
        self.setMinimumSize(1100, 700)
        self._build_ui()
        self._check_server_status()
        self._refresh_charts()

    def _build_ui(self):
        toolbar = QToolBar()
        self.addToolBar(toolbar)

        upload_btn = QPushButton("Upload File")
        upload_btn.clicked.connect(self._upload)
        toolbar.addWidget(upload_btn)
        toolbar.addSeparator()

        toolbar.addWidget(QLabel("From:"))
        self.start_date = QDateEdit(QDate.currentDate().addMonths(-1))
        self.start_date.setCalendarPopup(True)
        toolbar.addWidget(self.start_date)

        toolbar.addWidget(QLabel("To:"))
        self.end_date = QDateEdit(QDate.currentDate())
        self.end_date.setCalendarPopup(True)
        toolbar.addWidget(self.end_date)

        self.group_combo = QComboBox()
        self.group_combo.addItems(["month", "day"])
        toolbar.addWidget(QLabel("Group by:"))
        toolbar.addWidget(self.group_combo)

        self.view_combo = QComboBox()
        self.view_combo.addItem("Expenses", "expense")
        self.view_combo.addItem("Earnings", "income")
        self.view_combo.addItem("Net", "net")
        toolbar.addWidget(QLabel("View:"))
        toolbar.addWidget(self.view_combo)

        refresh_btn = QPushButton("Refresh Charts")
        refresh_btn.clicked.connect(self._refresh_charts)
        toolbar.addWidget(refresh_btn)

        self.tabs = QTabWidget()
        self.tab_cat = QWidget()
        self.tab_timeline = QWidget()
        self.tab_dupes = QWidget()
        self.tabs.addTab(self.tab_cat, "Categories")
        self.tabs.addTab(self.tab_timeline, "Timeline")
        self.tabs.addTab(self.tab_dupes, "Duplicates")
        for tab in (self.tab_cat, self.tab_timeline, self.tab_dupes):
            tab.setLayout(QVBoxLayout())

        self.setCentralWidget(self.tabs)
        self.setStatusBar(QStatusBar())

    def _check_server_status(self):
        if not check_server():
            self.statusBar().showMessage(
                "⚠ Windows PC server not reachable — check it is running on port 8000"
            )

    def _date_str(self, widget):
        return widget.date().toString("yyyy-MM-dd")

    def _refresh_charts(self):
        if not check_server():
            self.statusBar().showMessage("Server offline — charts cannot be refreshed")
            return
        start = self._date_str(self.start_date)
        end = self._date_str(self.end_date)
        group = self.group_combo.currentText()
        view = self.view_combo.currentData()
        for layout, fig in [
            (self.tab_cat.layout(), category_chart(start, end, view)),
            (self.tab_timeline.layout(), timeline_chart(group, start, end, view)),
        ]:
            while layout.count():
                layout.takeAt(0).widget().deleteLater()
            layout.addWidget(FigureCanvas(fig))
        self._refresh_dupes()

    def _refresh_dupes(self):
        layout = self.tab_dupes.layout()
        while layout.count():
            layout.takeAt(0).widget().deleteLater()
        dupes = client.get_duplicates()
        self.tabs.setTabText(2, f"Duplicates ({len(dupes)})")
        table = QTableWidget(len(dupes), 7)
        table.setHorizontalHeaderLabels(
            ["ID", "Date", "Description", "Amount", "Category", "Source", "Action"]
        )
        for row, tx in enumerate(dupes):
            for col, val in enumerate(
                [
                    str(tx["id"]),
                    tx["date"],
                    tx["description"],
                    f"£{tx['amount_pence'] / 100:.2f}",
                    tx["category"],
                    tx["source_type"],
                ]
            ):
                table.setItem(row, col, QTableWidgetItem(val))
            action = QWidget()
            h = QHBoxLayout(action)
            h.setContentsMargins(2, 2, 2, 2)
            dismiss_btn = QPushButton("Dismiss")
            delete_btn = QPushButton("Delete")
            tx_id = tx["id"]
            dismiss_btn.clicked.connect(lambda _, i=tx_id: self._dismiss(i))
            delete_btn.clicked.connect(lambda _, i=tx_id: self._delete(i))
            h.addWidget(dismiss_btn)
            h.addWidget(delete_btn)
            table.setCellWidget(row, 6, action)
        table.resizeColumnsToContents()
        layout.addWidget(table)

    def _dismiss(self, tx_id):
        client.dismiss_duplicate(tx_id)
        self._refresh_dupes()

    def _delete(self, tx_id):
        client.delete_transaction(tx_id)
        self._refresh_dupes()

    def _upload(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Select File",
            "",
            "All supported (*.pdf *.jpg *.jpeg *.png *.webp *.csv *.tsv)"
            ";;PDF (*.pdf);;Images (*.jpg *.jpeg *.png *.webp);;CSV (*.csv *.tsv)",
        )
        if not path:
            return
        if not check_server():
            QMessageBox.critical(
                self,
                "Server offline",
                "Cannot import — Windows PC server is not reachable.",
            )
            return
        self.progress = QProgressDialog(
            "Extracting locally, sending to server...", None, 0, 0, self
        )
        self.progress.setWindowModality(Qt.WindowModality.WindowModal)
        self.progress.show()
        self.worker = ImportWorker(path)
        self.worker.finished.connect(self._on_import_done)
        self.worker.error.connect(self._on_import_error)
        self.worker.start()

    def _on_import_done(self, result):
        self.progress.close()
        n = result.get("inserted", 0)
        d = result.get("duplicates", 0)
        self.statusBar().showMessage(
            f"Imported {n} transactions. {d} duplicates flagged."
        )
        if result.get("errors"):
            QMessageBox.warning(self, "Import errors", "\n".join(result["errors"]))
        self._refresh_charts()

    def _on_import_error(self, msg):
        self.progress.close()
        QMessageBox.critical(self, "Import failed", msg)
