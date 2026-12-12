import os
import queue
import sys
import threading
import time
import math
import tkinter as tk
from tkinter import ttk
from tkinter import messagebox, simpledialog
from serial.tools.list_ports import comports
from analysis import record

root = tk.Tk()
root.title("Acoustic Analyzer")
root.configure(bg="#101b25", padx=24, pady=20)
events = queue.Queue()
incoming = queue.Queue()
transfer = threading.Lock()
status = tk.StringVar(value="Serial Monitor vor der Aufnahme schließen.")
port = tk.StringVar(value="COM3")

def scan():
    devices = [p.device for p in comports()] + [record.WLAN]
    ports["values"] = devices
    if port.get() not in devices:
        port.set(devices[0] if devices else "")
    start.config(state="normal" if devices else "disabled")
    fetch.config(state="normal" if port.get() == record.WLAN else "disabled")

def credentials():
    path = record.ROOT / "firmware/src/secrets.h"
    if not path.exists():
        messagebox.showerror("WLAN", "Zuerst die Firmware mit PlatformIO bauen.")
        return
    password = path.read_text().split('"')[1]
    root.clipboard_clear()
    root.clipboard_append(password)
    messagebox.showinfo("Acoustic-HW678", "Passwort kopiert. In Windows mit Acoustic-HW678 verbinden und mit Strg+V einfügen.\n\nDas Netz hat keinen Internetzugang.")

def notify(message):
    events.put((message, time.monotonic()))

def setup_home():
    if port.get() == record.WLAN:
        messagebox.showinfo("Heimnetz", "Einmal per USB anschließen und den COM-Port auswählen.")
        return
    ssid = simpledialog.askstring("Heimnetz über USB", "Name des 2,4-GHz-WLANs (SSID)\nDer ESP32 startet neu. Ungesicherte Aufnahmen gehen verloren.", parent=root)
    if not ssid:
        return
    password = simpledialog.askstring("Heimnetz", "WLAN-Passwort", show="*", parent=root)
    if password is None:
        return
    run(config=(ssid, password))

def capture(name, retrieve, config):
    with transfer:
        capture_locked(name, retrieve, config)

def capture_locked(name, retrieve, config):
    try:
        if config:
            with record.serial.Serial(name, 460800, timeout=1, write_timeout=3) as device:
                events.put(record.configure_home(device, *config, events.put))
            return
        if name == record.WLAN:
            data = record.wireless(notify, retrieve)
        else:
            with record.serial.Serial(name, 460800, timeout=1) as device:
                data = record.receive(device, notify)
        wav, report = record.save(data)
        events.put("Gespeichert · " + wav.name)
        os.startfile(str(report))
    except Exception as exc:
        events.put(str(exc))
    finally:
        events.put(None)

deadline = None

def poll():
    global deadline
    while not events.empty():
        message = events.get()
        deadline = None
        if isinstance(message, tuple):
            message, stamp = message
            if message.startswith("Aufnahme läuft"):
                deadline = stamp + 10
                message = "Aufnahme läuft"
            else:
                timer.set("0,0 s")
        if message is None:
            timer.set("10,0 s")
            ports.config(state="readonly")
            refresh.config(state="normal")
            home.config(state="normal")
            root.protocol("WM_DELETE_WINDOW", root.destroy)
            scan()
            return
        status.set(message)
    if deadline is not None:
        ticks = max(0, math.ceil((deadline - time.monotonic()) * 10))
        timer.set(f"{ticks // 10},{ticks % 10} s")
    root.after(50, poll)

def run(retrieve=False, config=None):
    for widget in (start, ports, refresh, fetch, home):
        widget.config(state="disabled")
    root.protocol("WM_DELETE_WINDOW", root.bell)
    timer.set("–")
    status.set("Verbinde mit " + port.get() + " …")
    threading.Thread(target=capture, args=(port.get(), retrieve, config)).start()
    poll()

def folder(name):
    path = record.ROOT / name
    path.mkdir(exist_ok=True)
    os.startfile(str(path))

def listen_once():
    try:
        endpoint = record.discover(poll=True)
        if endpoint is None:
            incoming.put("WLAN bereit · Warte auf Tasteraufnahme")
        else:
            with transfer:
                wav = record.wireless(incoming.put, endpoint=endpoint, auto=True)
            incoming.put("Gespeichert · " + wav.name)
    except Exception as exc:
        incoming.put(str(exc))
    finally:
        incoming.put(None)

def listen():
    if enabled.get() and not transfer.locked():
        threading.Thread(target=listen_once, daemon=True).start()
        check_incoming()
    else:
        root.after(1000, listen)

def check_incoming():
    while not incoming.empty():
        message = incoming.get()
        if message is None:
            root.after(1500, listen)
            return
        if message.startswith("Gespeichert"):
            status.set(message)
        receiver.set(message)
    root.after(100, check_incoming)

tk.Label(root, text="ACOUSTIC  /  ANALYZER", bg="#101b25", fg="#69ddce",
         font=("Segoe UI", 18, "bold")).grid(row=0,columnspan=3,sticky="w")
tk.Label(root,text="HW678     •     48 kHz     /     Mono     /     PCM 16",bg="#101b25",
         fg="white").grid(row=1,columnspan=3,sticky="w",pady=10)
ports = ttk.Combobox(root,textvariable=port,state="readonly",width=10)
ports.grid(row=2,column=0)
refresh = ttk.Button(root,text="Neu suchen",command=scan)
refresh.grid(row=2,column=1,padx=10)
start = tk.Button(root,text="●   Aufnahme  10 s",command=run,bg="#69ddce",
                  font=("Segoe UI",11,"bold"),padx=16,relief="flat")
start.grid(row=2,column=2)
tk.Label(root,textvariable=status,wraplength=430,fg="white",bg="#101b25",
         justify="left").grid(row=3,columnspan=3,pady=20,sticky="w")
ttk.Button(root,text="WAV-Dateien",command=lambda:folder("recordings")).grid(row=4,column=0)
ttk.Button(root,text="Auswertungen",command=lambda:folder("exports")).grid(row=4,column=2)
timer = tk.StringVar(value="10,0 s")
tk.Label(root, textvariable=timer, font=("Consolas", 26, "bold"),
         fg="#69ddce", bg="#101b25").grid(row=5, columnspan=3, pady=(16,0))
fetch = ttk.Button(root,text="Letzte holen",command=lambda: run(True))
fetch.grid(row=6,column=2,pady=8)
ttk.Button(root,text="Hotspot-Passwort kopieren",command=credentials).grid(row=6,column=0,columnspan=2)
home = ttk.Button(root,text="Heimnetz einrichten (USB)",command=setup_home)
home.grid(row=7,columnspan=3,pady=6)
enabled = tk.BooleanVar(value=True)
receiver = tk.StringVar(value="Suche Analyzer …")
tk.Checkbutton(root, text="Tasteraufnahmen automatisch per WLAN speichern",
               variable=enabled, bg="#101b25", fg="white", selectcolor="#101b25",
               command=lambda: receiver.set("Suche Analyzer …" if enabled.get() else "Aus")).grid(row=8,columnspan=3)
tk.Label(root,textvariable=receiver,fg="#69ddce",bg="#101b25",wraplength=390).grid(row=9,columnspan=3)
if "--test" not in sys.argv:
    root.after(500, listen)
ports.bind("<<ComboboxSelected>>",lambda event: scan())
scan()
if "--test" in sys.argv:
    root.after(100,root.destroy)
root.mainloop()
