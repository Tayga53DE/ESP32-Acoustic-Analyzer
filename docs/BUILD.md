# Wiring and first recording

## Assemble

Disconnect power. Read the labels on your own breakout. With the component side facing you and both USB sockets at the top, the tested HW678 has COM on the left. Keep wires short and leave the microphone port unobstructed.

| INMP441 | HW678 | Role |
| --- | --- | --- |
| VDD | 3V3 | 3.3 V only |
| GND | GND | Common ground |
| L/R | GND | Select the left slot |
| SCK | GPIO15 | Bit clock |
| WS | GPIO16 | Word select |
| SD | GPIO17 | Microphone data |

Bridge L/R to GND on the breakout to use five wires. For an optional normally open push button, connect GPIO18 to GND through the switch. The firmware enables the pull-up. The on-board BOOT button also works after startup. Release it before power-on or reset.

## Flash and start

1. Install PlatformIO IDE in VS Code. Open **firmware** as the project. Connect the COM socket with a USB data cable.
2. Run **Build**, then **Upload**. The first build generates `firmware/src/secrets.h`. Keep the same checkout for the desktop app. A new key requires a new upload.
3. Close the serial monitor. Follow the [Python setup](../README.md#try-it-without-hardware) from the project root and run the following command.

```powershell
.\.venv\Scripts\pythonw.exe Analyzer.pyw
```

Choose the board's COM port. **Neu suchen** refreshes the list. Click **Aufnahme 10 s** and wait for the countdown before making sound. USB transfer takes roughly 21 seconds after capture. **WAV-Dateien** opens the audio folder and **Auswertungen** opens the reports.

## Wi-Fi

- **Home network.** Save any pending clips first. Select COM and click **Heimnetz einrichten (USB)**. Enter a 2.4 GHz network name and password. The ESP32 stores them in NVS and restarts. Wait for green, then select **WLAN** on the PC.
- **Away from home.** Without saved credentials the board starts its own network immediately. If joining fails at startup it switches after 15 seconds. Click **Hotspot-Passwort kopieren** and paste the key into the Windows connection prompt for **Acoustic-HW678**. This hotspot has no internet access. Restart the board to retry the home network after saving your clips.
- **Mobile capture.** Power the board from a power bank. Press BOOT briefly once per take. Leave the app running with **Tasteraufnahmen automatisch per WLAN speichern** checked. The PC must be on the same local network to collect files. **Letzte holen** downloads a separate copy of the latest clip and does not drain the queue.

| RGB LED | Meaning |
| --- | --- |
| Flashing amber / steady green | Joining router / joined with an IP address |
| Flashing blue / steady blue | Hotspot waiting / client associated |
| Flashing red / steady red | Connection lost / hotspot startup failed |
| Purple | Four queued clips. Further presses are ignored until collection. |

The LED retains its state during capture and transfer. It is not a recording indicator.

## Bench checks

1. Check the startup line at 460800 baud for 16 MiB flash and 8 MiB PSRAM. Close the monitor before using the app. Opening COM can reset the board.
2. Record a quiet room, then a 1 kHz tone. Expect a ten-second, 960,044-byte WAV and a horizontal band near 1 kHz in the second report.
3. With the app closed, capture two separate clips. Reopen it on the same network. Confirm two distinct files arrive and no duplicates appear on restart.
4. If discovery fails, check client isolation, VPN routing, UDP 48322 and TCP 48321. Use one analyzer per network. If the key differs, rebuild and upload from the PC's checkout.
