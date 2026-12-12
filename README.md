# Acoustic Analyzer

**A pocket recorder built from an ESP32-S3, one digital microphone and five wires.**

Press BOOT to capture ten seconds of sound. Walk back into Wi-Fi range and the Windows app can collect your recordings. Each WAV comes with a local browser report. Click a feature in the spectrogram to hear the corresponding moment.

[Auf Deutsch](docs/DE.md) · [Wiring and first recording](docs/BUILD.md) · [Technical notes](docs/DESIGN.md) · [MIT license](LICENSE)

![Reference signal with a steady 1 kHz note, a rising sweep and two short tones](docs/reference.svg)

*Generated from synthetic audio. The sweep runs from 500 Hz to 12.5 kHz. The tones at 7.5 and 8.5 seconds have the same frequency but different levels.*

## Try it without hardware

Use Windows with Python 3.14 including Tk. Open PowerShell in the extracted project folder.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe demo.py
Start-Process .\exports\Reference.html
```

Open the report in a desktop browser. Keep `exports` and `recordings` beside each other so that playback works. The report uses local JavaScript and needs no server.

## Build the recorder

You need an HW678 ESP32-S3 N16R8, an INMP441 breakout, jumper wires, a USB data cable and PlatformIO. The [build guide](docs/BUILD.md) covers wiring, firmware upload, first capture and Wi-Fi setup. The Windows interface is in German. The guide translates its controls.

| Use | Action | Result |
| --- | --- | --- |
| At the desk | Select the COM port and press **Aufnahme 10 s** | Capture and download over USB |
| On the same network | Select **WLAN** and press **Aufnahme 10 s** | Capture and download over Wi-Fi |
| Walking around | Press BOOT or an external button | Queue a clip for automatic Wi-Fi collection |

**Storage is volatile.** Up to four button recordings fit in the queue. Keep the board powered until the files arrive. A purple LED means the queue is full.

## What you can measure

- Mono PCM16 at 48 kHz, 480,000 samples per file.
- Waveform with minimum and maximum amplitude per 10 ms interval.
- Spectrogram with 2,048-sample Hann windows and a 10 ms hop.
- Digital levels in dBFS. The microphone is uncalibrated. Absolute sound pressure and calibrated vibration measurements are outside the scope of this build.

## Verify the checkout

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe Analyzer.pyw --test
```

The tests cover WAV export, the reference signal, simulated Wi-Fi transfers, corruption and lost acknowledgments. See [bench checks](docs/BUILD.md#bench-checks) for the physical tests. Built for the HW678 and Windows. Other board layouts may need different pins.

This edition includes the recorder and analysis code. It does not need speech models, a cloud account or an API key.
