import csv
import traceback
from qgis.core import QgsTask, QgsFeature, QgsGeometry, QgsSpatialIndex
from qgis.PyQt.QtCore import pyqtSignal
from . import geokoder_rust 

class GeocodingTask(QgsTask):
    finishedProcessing = pyqtSignal(list, list, bool)

    def __init__(self, csv_path, txt_path, idx_city, idx_street, idx_house, idx_zip, delimiter, bdot_layer):
        super().__init__("GeoStream Async Geocoding", QgsTask.CanCancel)
        self.csv_path = csv_path
        self.txt_path = txt_path
        self.idx_city = idx_city
        self.idx_street = idx_street
        self.idx_house = idx_house
        self.idx_zip = idx_zip
        self.delimiter = delimiter
        self.bdot_layer = bdot_layer
        
        self.points = []
        self.errors = []

    def run(self):
        try:
            with open(self.csv_path, mode='r', encoding='utf-8') as f:
                reader = csv.reader(f, delimiter=self.delimiter)
                rows = list(reader)

            if len(rows) > 0:
                rows.pop(0)

            total_rows = len(rows)
            if total_rows == 0:
                return True

            spIndex = None
            if self.bdot_layer is not None:
                spIndex = QgsSpatialIndex(self.bdot_layer.getFeatures(), flags=QgsSpatialIndex.FlagStoreFeatureGeometries)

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
                        parcel_num = result.pobierz_dzialke() if result.pobierz_dzialke() is not None else "Brak"

                        
                        typ_budynku = "Nie badano (Brak warstwy BUBD)"
                        
                        if spIndex and x_coord != 0.0:
                            typ_budynku = "Poza obrysem budynku" 
                            bbox = geom.buffer(1.0, 5).boundingBox() 
                            intersecting_ids = spIndex.intersects(bbox)
                            
                            for feature_id in intersecting_ids:
                                bdot_feature = self.bdot_layer.getFeature(feature_id)
                                if bdot_feature.geometry().intersects(geom):
                                    try:
                                        funkcja_budynku = bdot_feature.attribute("FSBUD")
                                        if not funkcja_budynku or str(funkcja_budynku).upper() == "NULL":
                                            funkcja_budynku = bdot_feature.attribute("FOBUD")
                                            
                                        if funkcja_budynku and str(funkcja_budynku).upper() != "NULL":
                                            typ_budynku = str(funkcja_budynku).capitalize()
                                        else:
                                            typ_budynku = "Budynek o nieznanej funkcji"
                                    except Exception:
                                        typ_budynku = "Błąd czytania kolumn BDOT"
                                    break 

                        feat.setAttributes([
                            rust_data[0], rust_data[1], rust_data[2], rust_data[3], 
                            x_coord, y_coord, parcel_num, typ_budynku
                        ])
                        
                        if isinstance(result, geokoder_rust.TypGeometrii.Punkt):
                            self.points.append(feat)

                progress = min(100, ((i + batch_size) / total_rows) * 100)
                self.setProgress(progress)

            return True

        except Exception as e:
            blad_info = traceback.format_exc()
            self.errors.append(f"\nCRASH WTYCZKI W PYTHONIE:\n{blad_info}\n")
            return False

    def finished(self, result):
        self.finishedProcessing.emit(self.points, self.errors, result)