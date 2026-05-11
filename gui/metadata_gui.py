"""
Original PyQt5 desktop GUI for ECW STAC Metadata Generator.
Preserved as reference. The web version replaces this application.

To use the original desktop version:
    pip install PyQt5
    python gui/metadata_gui.py
"""

import os
import subprocess
import tempfile

from PyQt5.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QFormLayout, QLineEdit,
    QPushButton, QFileDialog, QMessageBox, QTextEdit, QDoubleSpinBox,
    QDateTimeEdit, QComboBox, QListWidget, QHBoxLayout
)
from PyQt5.QtCore import QDateTime


class MetadataGui(QWidget):
    def __init__(self):
        super().__init__()

        self.setWindowTitle("ECW STAC Metadata Generator")
        self.resize(850, 900)

        self.providers_data = []

        layout = QVBoxLayout()
        form = QFormLayout()

        self.osgeo_bat = QLineEdit(r"C:\OSGeo4W\OSGeo4W.bat")
        self.input_folder = QLineEdit()
        self.output_folder = QLineEdit()

        self.collection_id = QLineEdit("sentinel-2-rgb-tiles")

        self.acquisition_date = QDateTimeEdit()
        self.acquisition_date.setCalendarPopup(True)
        self.acquisition_date.setDisplayFormat("yyyy-MM-dd HH:mm:ss")
        self.acquisition_date.setDateTime(QDateTime.currentDateTime())

        self.start_date = QDateTimeEdit()
        self.start_date.setCalendarPopup(True)
        self.start_date.setDisplayFormat("yyyy-MM-dd HH:mm:ss")
        self.start_date.setDateTime(QDateTime.currentDateTime())

        self.end_date = QDateTimeEdit()
        self.end_date.setCalendarPopup(True)
        self.end_date.setDisplayFormat("yyyy-MM-dd HH:mm:ss")
        self.end_date.setDateTime(QDateTime.currentDateTime())

        self.platform = QLineEdit("sentinel-2a")
        self.constellation = QLineEdit("sentinel-2")
        self.mission = QLineEdit("S2")
        self.instruments = QLineEdit("MSI")

        self.cloud_cover = QDoubleSpinBox()
        self.cloud_cover.setRange(0, 100)
        self.cloud_cover.setValue(0)

        self.gsd = QLineEdit()
        self.gsd.setPlaceholderText("Example: 10m, 90m, 0.5m or leave empty for auto")

        self.description = QLineEdit("Sentinel-2 orthorectified RGB image")
        self.product_level = QLineEdit("L1C")
        self.sat_id = QLineEdit("sat id")
        self.rd_type = QLineEdit("rgb")

        self.provider_name = QLineEdit()
        self.provider_name.setPlaceholderText("Example: Maxar Technologies")

        self.provider_role = QComboBox()
        self.provider_role.addItems(["producer", "licensor", "processor", "host"])

        self.provider_url = QLineEdit()
        self.provider_url.setPlaceholderText("Optional URL")

        self.provider_list = QListWidget()

        add_provider_btn = QPushButton("Add Provider")
        add_provider_btn.clicked.connect(self.add_provider)

        remove_provider_btn = QPushButton("Remove Selected Provider")
        remove_provider_btn.clicked.connect(self.remove_selected_provider)

        provider_buttons = QHBoxLayout()
        provider_buttons.addWidget(add_provider_btn)
        provider_buttons.addWidget(remove_provider_btn)

        btn_osgeo = QPushButton("Browse OSGeo4W.bat")
        btn_osgeo.clicked.connect(self.browse_osgeo)

        btn_input = QPushButton("Browse ECW Folder")
        btn_input.clicked.connect(self.browse_input)

        btn_output = QPushButton("Browse Output Folder")
        btn_output.clicked.connect(self.browse_output)

        form.addRow("OSGeo4W.bat:", self.osgeo_bat)
        form.addRow("", btn_osgeo)
        form.addRow("ECW Input Folder:", self.input_folder)
        form.addRow("", btn_input)
        form.addRow("Metadata Output Folder:", self.output_folder)
        form.addRow("", btn_output)
        form.addRow("Collection ID:", self.collection_id)
        form.addRow("Acquisition Date:", self.acquisition_date)
        form.addRow("Start Date:", self.start_date)
        form.addRow("End Date:", self.end_date)
        form.addRow("Platform:", self.platform)
        form.addRow("Constellation:", self.constellation)
        form.addRow("Mission:", self.mission)
        form.addRow("Instruments:", self.instruments)
        form.addRow("Cloud Cover:", self.cloud_cover)
        form.addRow("GSD:", self.gsd)
        form.addRow("Description:", self.description)
        form.addRow("Product Level:", self.product_level)
        form.addRow("Satellite ID:", self.sat_id)
        form.addRow("RD Type:", self.rd_type)
        form.addRow("Provider Name:", self.provider_name)
        form.addRow("Provider Role:", self.provider_role)
        form.addRow("Provider URL:", self.provider_url)
        form.addRow("", provider_buttons)
        form.addRow("Providers List:", self.provider_list)

        self.log = QTextEdit()
        self.log.setReadOnly(True)

        run_btn = QPushButton("Generate Metadata Using OSGeo4W")
        run_btn.clicked.connect(self.generate_and_run_script)

        layout.addLayout(form)
        layout.addWidget(run_btn)
        layout.addWidget(self.log)
        self.setLayout(layout)

    def browse_osgeo(self):
        path, _ = QFileDialog.getOpenFileName(self, "Select OSGeo4W.bat", r"C:\OSGeo4W", "Batch files (*.bat)")
        if path:
            self.osgeo_bat.setText(path)

    def browse_input(self):
        folder = QFileDialog.getExistingDirectory(self, "Select ECW folder")
        if folder:
            self.input_folder.setText(folder)

    def browse_output(self):
        folder = QFileDialog.getExistingDirectory(self, "Select output folder")
        if folder:
            self.output_folder.setText(folder)

    def add_provider(self):
        name = self.provider_name.text().strip()
        role = self.provider_role.currentText().strip()
        url = self.provider_url.text().strip()

        if not name:
            QMessageBox.warning(self, "Provider Error", "Provider name is required.")
            return

        provider = {"name": name, "roles": [role]}
        if url:
            provider["url"] = url

        self.providers_data.append(provider)
        display_text = f"{name} | {role}"
        if url:
            display_text += f" | {url}"
        self.provider_list.addItem(display_text)
        self.provider_name.clear()
        self.provider_url.clear()

    def remove_selected_provider(self):
        row = self.provider_list.currentRow()
        if row < 0:
            QMessageBox.warning(self, "Provider Error", "Select a provider to remove.")
            return
        self.provider_list.takeItem(row)
        del self.providers_data[row]

    def log_message(self, message):
        self.log.append(message)
        QApplication.processEvents()

    def get_metadata(self):
        return {
            "INPUT_FOLDER": self.input_folder.text().strip(),
            "OUTPUT_FOLDER": self.output_folder.text().strip(),
            "COLLECTION_ID": self.collection_id.text().strip(),
            "ACQUISITION_DATE": self.acquisition_date.dateTime().toString("yyyy-MM-ddTHH:mm:ssZ"),
            "START_DATE": self.start_date.dateTime().toString("yyyy-MM-ddTHH:mm:ssZ"),
            "END_DATE": self.end_date.dateTime().toString("yyyy-MM-ddTHH:mm:ssZ"),
            "PLATFORM": self.platform.text().strip(),
            "CONSTELLATION": self.constellation.text().strip(),
            "MISSION": self.mission.text().strip(),
            "INSTRUMENTS": [x.strip() for x in self.instruments.text().split(",") if x.strip()],
            "CLOUD_COVER": self.cloud_cover.value(),
            "GSD": self.gsd.text().strip(),
            "DESCRIPTION": self.description.text().strip(),
            "PRODUCT_LEVEL": self.product_level.text().strip(),
            "SAT_ID": self.sat_id.text().strip(),
            "RD_TYPE": self.rd_type.text().strip(),
            "PROVIDERS": self.providers_data,
        }

    def generate_and_run_script(self):
        self.log.clear()
        osgeo_bat = self.osgeo_bat.text().strip()
        metadata = self.get_metadata()

        if not os.path.isfile(osgeo_bat):
            QMessageBox.critical(self, "Error", "OSGeo4W.bat was not found.")
            return
        if not os.path.isdir(metadata["INPUT_FOLDER"]):
            QMessageBox.critical(self, "Error", "Input ECW folder does not exist.")
            return
        if not metadata["OUTPUT_FOLDER"]:
            QMessageBox.critical(self, "Error", "Please select output folder.")
            return
        if not metadata["PROVIDERS"]:
            QMessageBox.critical(self, "Error", "Please add at least one provider.")
            return

        os.makedirs(metadata["OUTPUT_FOLDER"], exist_ok=True)
        self.log_message("Processing via OSGeo4W...")

        # (script generation logic omitted for brevity — see original source)


if __name__ == "__main__":
    import sys
    app = QApplication(sys.argv)
    window = MetadataGui()
    window.show()
    sys.exit(app.exec_())
