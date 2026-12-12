# Acoustic Analyzer · Kurzanleitung

Ein ESP32-S3 mit INMP441 zeichnet zehn Sekunden auf. Die Windows-App speichert WAV-Dateien in `recordings` und interaktive Berichte in `exports`. Beide Ordner zusammenlassen, damit die Wiedergabe im Browser funktioniert.

1. [Verdrahtung prüfen](BUILD.md#assemble). Nur 3,3 V verwenden. L/R mit GND verbinden.
2. Den Ordner `firmware` in PlatformIO öffnen. Über die COM-Buchse einmal Build und Upload ausführen. Danach den seriellen Monitor schließen.
3. In PowerShell im Hauptordner die folgenden Befehle ausführen. Für einen Test ohne Hardware genügen die ersten drei Zeilen. Dann `exports/Reference.html` öffnen.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe demo.py
.\.venv\Scripts\pythonw.exe Analyzer.pyw
```

Für WLAN über COM **Heimnetz einrichten (USB)** wählen. Bei grüner LED am PC **WLAN** auswählen. Unterwegs startet nach 15 Sekunden ohne Heimnetz der Hotspot **Acoustic-HW678**. Sein Passwort lässt sich im Programm kopieren.

BOOT nach dem Start kurz drücken. Bis zu vier Aufnahmen bleiben im PSRAM. Violett bedeutet voll. Die App darf während des Empfangs minimiert sein. Vor einem Reset oder Ausschalten prüfen, ob alle Dateien angekommen sind. 

Für eine erneute Installation auf demselben Gerät den Schlüssel `firmware/src/secrets.h` privat sichern oder mit neuem Schlüssel erneut flashen. Keine kompilierten Firmwaredateien weitergeben, sie enthalten diesen Schlüssel.
