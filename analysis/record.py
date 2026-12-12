"""Run with python record.py [COM3]. Close the serial monitor first."""
import base64
import datetime
from pathlib import Path
import sys
import time
import wave
import webbrowser
import zlib

import numpy as np
import serial
import socket
import hmac
ROOT = Path(__file__).resolve().parents[1]
RATE = 48000

WLAN = "WLAN"
def discover(poll=False):
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as udp:
        udp.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        udp.settimeout(1)
        for _ in range(1 if poll else 3):
            udp.sendto(b'HW678-POLL?' if poll else b'HW678-FIND?', ('255.255.255.255', 48322))
            try:
                reply, addr = udp.recvfrom(64)
            except socket.timeout:
                continue
            if poll and reply == b'HW678-IDLE':
                return None
            if reply == (b'HW678-PENDING' if poll else b'HW678-AUDIO'):
                return addr[0], 48321
    raise RuntimeError("Analyzer nicht gefunden. Gleiches WLAN und neue Firmware prüfen.")


def configure_home(device, ssid, password, notify):
    name, key = ssid.encode(), password.encode()
    if not 1 <= len(name) <= 32 or not 8 <= len(key) <= 63 or '\0' in ssid+password:
        raise ValueError("WLAN-Name 1–32 Bytes, Passwort 8–63 Bytes.")
    time.sleep(2)
    device.reset_input_buffer()
    device.write(b'C')
    def wait_for(prefixes, seconds):
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            msg = device.readline().strip()
            if msg == b'CONFIG ERROR':
                raise RuntimeError("Speichern fehlgeschlagen.")
            if msg.startswith(prefixes):
                return msg.decode(errors='replace')
        raise RuntimeError("Keine Bestätigung. Neue Firmware und COM-Port prüfen.")
    wait_for(b'CONFIG READY', 5)
    device.write(bytes([len(name),len(key)]) + name + key)
    wait_for(b'CONFIG SAVED', 5)
    notify("Gespeichert. ESP32 startet und sucht das Heimnetz …")
    result = wait_for((b'HOME ', b'HOTSPOT ', b'ERR WLAN'), 23)
    if result.startswith('HOME '):
        return "Heimnetz verbunden · " + result[5:] + " · Jetzt WLAN auswählen."
    return "Heimnetz nicht erreicht. " + result


def wireless(notify, fetch=False, endpoint=None, key=None, auto=False, root=ROOT):
    if key is None:
        key = (ROOT / 'firmware/src/secrets.h').read_text().split('"')[1].encode()
    endpoint = endpoint or discover()
    with socket.create_connection(endpoint, timeout=5) as conn:
        conn.settimeout(16)
        with conn.makefile('rb') as stream:
            nonce = stream.read(16)
            if len(nonce) != 16:
                raise RuntimeError("WLAN-Firmware aktualisieren.")
            command = b'A' if auto else (b'G' if fetch else b'R')
            conn.sendall(command + hmac.digest(key, nonce + command, 'sha256'))
            def line():
                msg = stream.readline(100).strip()
                if msg == b'ERR EMPTY':
                    raise RuntimeError("Noch keine Aufnahme im Speicher.")
                if msg.startswith(b'ERR'):
                    raise RuntimeError(msg.decode(errors='replace'))
                return msg
            if auto:
                import re
                match = re.fullmatch(rb'CLIP ([0-9a-f]{16})', line())
                if not match:
                    raise RuntimeError("Aufnahmekennung fehlt.")
                name = 'Audio_BOOT_' + match[1].decode()
                wav = root / 'recordings' / (name + '.wav')
                if wav.exists() and wav.stat().st_size == 960044:
                    conn.sendall(b'K')
                    if line() != b'OK':
                        raise RuntimeError("Bestätigung ausstehend.")
                    return wav
                conn.sendall(b'D')
            elif not fetch:
                if line() != b'START':
                    raise RuntimeError("Startsignal fehlt.")
                notify("Aufnahme läuft – 10 Sekunden")
            header = line()
            if not header.startswith(b'PCM48 '):
                raise RuntimeError("Ungültige Antwort vom Analyzer.")
            notify("Übertragung läuft …")
            data = stream.read(20 * RATE)
            if len(data) != 20 * RATE or zlib.crc32(data) != int(header[6:], 16):
                raise RuntimeError("Übertragung fehlerhaft. Letzte Aufnahme erneut holen.")
            if auto:
                wav, _ = save(data, root, name)
                conn.sendall(b'K')
                if line() != b'OK':
                    raise RuntimeError("Bestätigung ausstehend.")
                return wav
            return data



def receive(port, notify=lambda msg: print(msg, flush=True)):
    time.sleep(2)
    port.reset_input_buffer()
    port.write(b'R')
    deadline = time.monotonic() + 5
    started = False
    while time.monotonic() < deadline:
        line = port.readline().strip()
        if line.startswith(b'ERR '):
            raise RuntimeError(line.decode())
        if line == b'START':
            started = True
            notify('Aufnahme läuft – 10 Sekunden')
            deadline = time.monotonic() + 15
        if started and line.startswith(b'PCM48 '):
            crc = int(line.split()[1], 16)
            break
    else:
        raise RuntimeError('Keine Aufnahmeantwort. Firmware und Port prüfen.')
    notify('Übertragung läuft …')
    port.timeout = 40
    data = port.read(20 * RATE)
    if len(data) != 20 * RATE or zlib.crc32(data) != crc:
        raise RuntimeError('Übertragung unvollständig oder Prüfsumme falsch.')
    return data


def plots(data):
    x = np.frombuffer(data, '<i2').astype(float) / 32768
    envelope = x.reshape(1000, -1)
    bounds = np.stack((envelope.min(1), envelope.max(1)), axis=1)
    window = np.hanning(2048)
    frames = np.lib.stride_tricks.sliding_window_view(
        np.pad(x, 1024), 2048)[::480][:1000]
    amp = abs(np.fft.rfft(frames * window)) * (2 / window.sum())
    amp[:, [0, -1]] *= .5
    db = 20 * np.log10(np.maximum(amp, 1e-6))
    # Keep the strongest bin in each 93.75 Hz display row.
    pixels = db[:, :1024].reshape(1000, 256, 4).max(2)
    return bounds, np.clip((pixels + 100) * 2.55, 0, 255).astype('u1')


def save(data, root=ROOT, name=None):
    name = name or datetime.datetime.now().strftime('Audio_%Y%m%d_%H%M%S_%f')
    wav = root / 'recordings' / (name + '.wav')
    report = root / 'exports' / (name + '.html')
    for path in (wav, report):
        path.parent.mkdir(exist_ok=True, parents=True)
    bounds, pixels = plots(data)
    template = Path(__file__).with_name('report.html').read_text(encoding='utf8')
    report.write_text(template.replace('WAVNAME', wav.name)
                      .replace('BOUNDS', str(bounds.tolist()))
                      .replace('PIXELS', base64.b64encode(pixels.tobytes()).decode()),
                      encoding='utf8')
    temp = wav.with_suffix('.wav.part')
    with wave.open(str(temp), 'wb') as out:
        out.setparams((1, 2, RATE, 0, 'NONE', ''))
        out.writeframes(data)
    temp.replace(wav)
    return wav, report


if __name__ == '__main__':
    try:
        with serial.Serial(sys.argv[1] if len(sys.argv)>1 else 'COM3', 460800, timeout=1) as device:
            audio = receive(device)
        wav, report = save(audio)
        print(wav, report, sep='\n')
        webbrowser.open(report.as_uri())
    except (OSError, RuntimeError, ValueError) as error:
        sys.exit(str(error))
