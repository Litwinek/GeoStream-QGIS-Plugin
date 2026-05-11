from qgis.PyQt.QtWidgets import QAction, QDialog, QVBoxLayout, QPushButton, QLabel, QFileDialog, QComboBox, QFormLayout, QGroupBox
from qgis.PyQt.QtGui import QIcon
from qgis.core import QgsApplication, QgsVectorLayer, QgsProject
from qgis.gui import QgsMapLayerComboBox
from qgis.core import QgsMapLayerProxyModel
import os
import csv
from .geocoding_task import GeocodingTask

class GeoStreamPlugin:
    def __init__(self, iface):
        self.iface = iface
        self.action = None

    def initGui(self):
        icon_path = os.path.join(os.path.dirname(__file__), 'icon.png')
        self.action = QAction(QIcon(icon_path), "GeoStream: Fast Geocoder", self.iface.mainWindow())
        self.action.triggered.connect(self.run)
        self.iface.addToolBarIcon(self.action)
        self.iface.addPluginToMenu("&GeoStream Tools", self.action)

    def unload(self):
        self.iface.removeToolBarIcon(self.action)
        self.iface.removePluginMenu("&GeoStream Tools", self.action)

    def run(self):
        self.dialog = PluginDialog(self.iface)
        self.dialog.show()

class PluginDialog(QDialog):
    def __init__(self, iface):
        super().__init__()
        self.iface = iface
        self.setWindowTitle("GeoStream Engine")
        self.resize(550, 500)
        self.csv_path = ""
        self.txt_path = ""

        layout = QVBoxLayout()

        group_main = QGroupBox("Ustawienia Pliku")
        form_settings = QFormLayout()
        
        self.cb_delimiter = QComboBox()
        self.cb_delimiter.addItem("Średnik (;)", ";")
        self.cb_delimiter.addItem("Przecinek (,)", ",")
        self.cb_delimiter.addItem("Tabulacja (TAB)", "\t")
        self.cb_delimiter.addItem("Spacja ( )", " ")
        self.cb_delimiter.currentIndexChanged.connect(self.load_headers)
        form_settings.addRow("Separator w pliku:", self.cb_delimiter)
        
        group_main.setLayout(form_settings)
        layout.addWidget(group_main)

        group_csv = QGroupBox("Źródło Adresów")
        form_csv = QFormLayout()
        
        self.btn_csv = QPushButton("Wybierz plik z adresami (.csv / .txt)")
        self.btn_csv.clicked.connect(self.select_csv_file)
        form_csv.addRow(self.btn_csv)

        self.cb_city = QComboBox()
        self.cb_street = QComboBox()
        self.cb_house = QComboBox()
        self.cb_zip = QComboBox()
        
        form_csv.addRow("Kolumna z Miastem:", self.cb_city)
        form_csv.addRow("Kolumna z Ulicą:", self.cb_street)
        form_csv.addRow("Kolumna z Numerem:", self.cb_house)
        form_csv.addRow("Kolumna z Kodem (opcjonalnie):", self.cb_zip)
        
        group_csv.setLayout(form_csv)
        layout.addWidget(group_csv)

        # --- SEKCJA 3: LOKALNA ANALIZA (BUBD_A) ---
        group_local = QGroupBox("Lokalna Analiza Przestrzenna")
        form_local = QFormLayout()
        
        self.lbl_info = QLabel("Jeśli została wgrana warstwa budynków (BUBD_A) do QGIS,\nproszę wybrać ją poniżej, by określić fizyczną klasę budynku:")
        self.lbl_info.setStyleSheet("color: gray; font-style: italic;")
        form_local.addRow(self.lbl_info)

        self.layer_combo = QgsMapLayerComboBox()
        self.layer_combo.setFilters(QgsMapLayerProxyModel.VectorLayer)
        self.layer_combo.setAllowEmptyLayer(True)
        form_local.addRow("Warstwa BUBD_A:", self.layer_combo)
        
        group_local.setLayout(form_local)
        layout.addWidget(group_local)

        # --- SEKCJA 4: BŁĘDY I URUCHOMIENIE ---
        self.btn_txt = QPushButton("Wybierz plik na błędy (.txt)")
        self.btn_txt.clicked.connect(self.select_txt_file)
        layout.addWidget(self.btn_txt)

        self.btn_run = QPushButton("GEOKODUJ")
        self.btn_run.setStyleSheet("background-color: #2196F3; color: white; font-weight: bold; padding: 12px; font-size: 14px;")
        self.btn_run.setEnabled(False)
        self.btn_run.clicked.connect(self.start_geocoding)
        layout.addWidget(self.btn_run)

        self.setLayout(layout)

    def select_csv_file(self):
        file_path, _ = QFileDialog.getOpenFileName(self, "Wybierz plik z adresami", "", "Pliki tekstowe (*.csv *.txt);;Wszystkie pliki (*.*)")
        if file_path:
            self.csv_path = file_path
            self.btn_csv.setText(os.path.basename(file_path))
            self.load_headers()
            self.check_readiness()

    def load_headers(self):
        if not self.csv_path:
            return

        selected_delimiter = self.cb_delimiter.currentData()

        try:
            with open(self.csv_path, mode='r', encoding='utf-8') as f:
                reader = csv.reader(f, delimiter=selected_delimiter)
                headers = next(reader, [])
                
            combo_boxes = [self.cb_city, self.cb_street, self.cb_house, self.cb_zip]
            for cb in combo_boxes:
                cb.clear()
                cb.addItem("-- Brak --")
                cb.addItems(headers)
                
            if len(headers) > 0: 
                self.cb_city.setCurrentIndex(1)
            if len(headers) > 1: 
                self.cb_street.setCurrentIndex(2)
            if len(headers) > 2: 
                self.cb_house.setCurrentIndex(3)
            if len(headers) > 3: 
                self.cb_zip.setCurrentIndex(4)
        except Exception:
            pass 

    def select_txt_file(self):
        file_path, _ = QFileDialog.getSaveFileName(self, "Wybierz plik na błędy", "bledy.txt", "Pliki TXT (*.txt)")
        if file_path:
            self.txt_path = file_path
            self.btn_txt.setText(os.path.basename(file_path))
            self.check_readiness()

    def check_readiness(self):
        if self.csv_path and self.txt_path:
            self.btn_run.setEnabled(True)

    def start_geocoding(self):
        idx_city = self.cb_city.currentIndex() - 1
        idx_street = self.cb_street.currentIndex() - 1
        idx_house = self.cb_house.currentIndex() - 1
        idx_zip = self.cb_zip.currentIndex() - 1
        selected_delimiter = self.cb_delimiter.currentData()
        
        selected_bdot_layer = self.layer_combo.currentLayer()

        # BEZ KLUCZA API!
        task = GeocodingTask(
            self.csv_path, 
            self.txt_path, 
            idx_city, 
            idx_street, 
            idx_house, 
            idx_zip, 
            selected_delimiter, 
            selected_bdot_layer 
        )
        task.finishedProcessing.connect(self.on_task_finished)
        QgsApplication.taskManager().addTask(task)
        self.close()

    def on_task_finished(self, points, errors, success):
        if errors:
            with open(self.txt_path, mode='w', encoding='utf-8') as f:
                f.writelines(errors)
            self.iface.messageBar().pushWarning("GeoStream", f"Zapisano logi/błędy w pliku TXT!")

        if not success:
            self.iface.messageBar().pushWarning("GeoStream", "Przerwano proces. Zajrzyj do pliku TXT!")
            return

        if points:
            layer_def = "Point?crs=epsg:2180&field=Miasto:string&field=Ulica:string&field=Numer:string&field=Kod:string&field=X_92:double&field=Y_92:double&field=Nr_Dzialki:string&field=Klasa_BUBD:string"
            layer = QgsVectorLayer(layer_def, "Sklasyfikowane Adresy", "memory")
            layer.dataProvider().addFeatures(points)
            QgsProject.instance().addMapLayer(layer)

        self.iface.messageBar().pushSuccess("GeoStream", f"Sukces! Przeanalizowano {len(points)} adresów.")