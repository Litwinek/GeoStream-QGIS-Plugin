import csv
from qgis.core import QgsTask, QgsFeature, QgsGeometry
from qgis.PyQt.QtCore import pyqtSignal
from . import geokoder_rust 

class GeocodingTask(QgsTask):
    finishedProcessing = pyqtSignal(list, list, bool)

    def __init__(self, csv_path, txt_path, idx_city, idx_street, idx_house, idx_zip, delimiter):
        super().__init__("GeoStream Async Geocoding", QgsTask.CanCancel)
        self.csv_path = csv_path
        self.txt_path = txt_path
        self.idx_city = idx_city
        self.idx_street = idx_street
        self.idx_house = idx_house
        self.idx_zip = idx_zip
        self.delimiter = delimiter
        self.points = []
        self.errors = []

    def run(self):
        with open(self.csv_path, mode='r', encoding='utf-8') as f:
            reader = csv.reader(f, delimiter=self.delimiter)
            rows = list(reader)

        if len(rows) > 0:
            rows.pop(0) # Remove header

        total_rows = len(rows)
        if total_rows == 0:
            return True

        batch_size = 50
        
        for i in range(0, total_rows, batch_size):
            if self.isCanceled():
                return False

            batch_rows = rows[i:i + batch_size]
            rust_batch = []
            
            for w in batch_rows:
                city = w[self.idx_city].strip() if self.idx_city >= 0 and self.idx_city < len(w) else ""
                street = w[self.idx_street].strip() if self.idx_street >= 0 and self.idx_street < len(w) else ""
                house = w[self.idx_house].strip() if self.idx_house >= 0 and self.idx_house < len(w) else ""
                zip_code = w[self.idx_zip].strip() if self.idx_zip >= 0 and self.idx_zip < len(w) else ""
                rust_batch.append((city, street, house, zip_code))

            # Triggering Rust Async Engine
            rust_results = geokoder_rust.geokoduj_paczke(rust_batch)

            for idx, result in enumerate(rust_results):
                raw_row_string = self.delimiter.join(batch_rows[idx])
                
                if isinstance(result, geokoder_rust.TypGeometrii.Blad):
                    self.errors.append(f"{raw_row_string}{self.delimiter}{result.pobierz_tekst()}\n")
                else:
                    geom = QgsGeometry().fromWkt(result.pobierz_tekst())
                    feat = QgsFeature()
                    feat.setGeometry(geom)
                    
                    rust_data = rust_batch[idx]
                    x_coord = result.pobierz_x() if result.pobierz_x() is not None else 0.0
                    y_coord = result.pobierz_y() if result.pobierz_y() is not None else 0.0
                    registration_plot_number = result.pobierz_dzialke() if result.pobierz_dzialke() is not None else "Brak"

                    feat.setAttributes([rust_data[0], rust_data[1], rust_data[2], rust_data[3], x_coord, y_coord, registration_plot_number])
                    
                    if isinstance(result, geokoder_rust.TypGeometrii.Punkt):
                        self.points.append(feat)

            progress = min(100, ((i + batch_size) / total_rows) * 100)
            self.setProgress(progress)

        return True

    def finished(self, result):
        self.finishedProcessing.emit(self.points, self.errors, result)