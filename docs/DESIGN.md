# Capture path

The ESP32 clocks the microphone at 48 kHz with two 32-bit I²S slots (3.072 MHz bit clock). The firmware selects the left slot and keeps its top 16 bits. It collects 480,000 mono frames before transfer. The relative time of frame n is n / 48000 seconds at the nominal rate. File times reflect PC storage, not a synchronized capture clock.

Two 960,000-byte buffers hold the current and previous clip. Button captures allocate up to four additional buffers on demand. A failed I²S read or reported queue overrun aborts capture. A reset loses all six buffers.

## Transport

USB runs at 460800 baud. R starts recording. The receiver expects START, then PCM48 with a hexadecimal CRC32 and 960,000 little-endian bytes. The Wi-Fi client discovers the device by UDP broadcast on 48322. TCP 48321 uses a fresh 16-byte challenge and HMAC-SHA256 over challenge plus command. R records, G retrieves the last clip and A collects a queued clip. The PC confirms queued storage with K. A random clip ID makes retries idempotent when the final response is lost.

Use a trusted LAN. HMAC authenticates commands to the device. It does not encrypt audio or authenticate the device to the PC. The generated hotspot password is also the command key. Protect the clipboard, build output and local secrets file. Do not share recordings or reports unintentionally. The report embeds derived waveform and spectral data.

## Display

The waveform auto-scales per file. Compare the scale labels before comparing amplitude. The Hann FFT bin spacing is 23.4375 Hz. Each display row retains the maximum of four neighboring bins (93.75 Hz). A frame spans 42.67 ms even though adjacent frame centers are 10 ms apart. Frequencies up to 24 kHz are plotted by convention. The actual useful microphone bandwidth is narrower.
