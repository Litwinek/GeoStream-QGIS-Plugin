<p align="center">
  <img src="icon.png" width="150" title="GeoStream Logo">
</p>
# 🌍 GeoStream: Asynchroniczny Geokoder UUG (QGIS)

**GeoStream** to wtyczka do oprogramowania QGIS, zaprojektowana w celu optymalizacji i drastycznego przyspieszenia procesów geokodowania masowego z wykorzystaniem polskich usług przestrzennych (UUG oraz ULDK).

Narzędzie wykorzystuje architekturę hybrydową – lekki interfejs w języku Python połączony z wysoce wydajnym, skompilowanym silnikiem asynchronicznym napisanym w języku **Rust**.

---

##  Główne Funkcje

*    **Asynchroniczna Prędkość (Silnik Tokio):** Dzięki zastosowaniu środowiska `tokio` z Rusta, wtyczka przetwarza zapytania równolegle (paczkami po 50 adresów jednocześnie), eliminując problem zamrażania interfejsu (GIL) w QGIS.
*    **Inteligentny Fallback:** Wbudowany algorytm, który automatycznie wykrywa i neutralizuje częste błędy wyszukiwarki GUGiK. W przypadku odrzucenia poprawnego adresu z powodu błędnego kodu pocztowego, silnik w locie koryguje zapytanie i ratuje rekord przed statusem błędu.
*   **Wzbogacanie o Działki Ewidencyjne:** Zgeokodowane współrzędne w układzie PUWG 1992 są natychmiast, w tym samym przebiegu asynchronicznym, odpytywane w usłudze **ULDK**, aby zwrócić do QGIS-a oficjalny identyfikator działki.
*   **Lokalna Klasyfikacja Budynków (BDOT10k):** Wtyczka pozwala na wskazanie w QGIS dowolnej warstwy poligonowej budynków (BUBD_A). Używając błyskawicznych indeksów przestrzennych (`QgsSpatialIndex`), wtyczka automatycznie sprawdza "tożsamość" adresu (np. *Budynek Mieszkalny*, *Obiekt Edukacji*, *Budynek Sakralny*).

---

## ⚙️ Architektura Rozwiązania (Zamknięty Rdzeń)

Projekt realizuje model **Closed-Core / Open-Frontend**, rozdzielając interfejs od zastrzeżonej logiki biznesowej:

1.  **Frontend (`plugin_ui.py`, `geocoding_task.py`):** Kod Open-Source napisany w PyQGIS. Odpowiada za dynamiczne mapowanie kolumn z CSV, integrację z Canvasem QGIS-a (zadania w tle `QgsTask`) oraz lokalne analizy `Point-in-Polygon`.
2.  **Backend (`geokoder_rust.pyd`):** Skompilowane rozszerzenie C-extension. Kryje w sobie asynchroniczny silnik sieciowy odpowiedzialny za zarządzanie zasobami (Concurrency), obsługę protokołów HTTP oraz parsowanie struktury danych bez obciążania głównego wątku Pythona.
