#include <Arduino.h>
#include <esp32-hal-rgb-led.h>
#include <driver/i2s.h>
#include <WiFi.h>
#include "secrets.h"

static NetworkServer server(48321);
static int16_t *pcm, *scratch;
static uint32_t checksum;
static bool ready, wifiReady;
#include "home_wifi.h"

static void networkLed(bool full=false) {
  // Low brightness. Only write on transitions, outside audio capture.
  static uint32_t previous = 0xffffffff;
  const bool on = millis() % 1000 < 500;
  uint32_t color;
  if (full) color = 0x14000f;
  else if (joining) color = on ? 0x180900 : 0;
  else if (!wifiReady) color = 0x180000;
  else if (WiFi.getMode() == WIFI_AP)
    color = (WiFi.softAPgetStationNum() || on) ? 0x000018 : 0;
  else if (WiFi.status() == WL_CONNECTED && WiFi.localIP() != IPAddress(0,0,0,0))
    color = 0x001800;
  else color = on ? 0x180000 : 0;
  if (previous != color) {
    rgbLedWrite(RGB_BUILTIN, (color >> 16) & 255, (color >> 8) & 255, color & 255);
    previous = color;
  }
}
static bool armed = false;
constexpr int keyPin = 18;

bool pressed() {
  return digitalRead(keyPin) == LOW || digitalRead(0) == LOW;
}

bool trigger() {
  static bool previous = false;
  static unsigned long changed = 0;
  bool down = pressed();
  if (down != previous) {
    previous = down;
    changed = millis();
  }
  if (millis() - changed < 30) return false;
  if (!down) armed = true;
  if (!down || !armed) return false;
  armed = false;
  return true;
}

constexpr auto port = I2S_NUM_0;
constexpr size_t countFrames = 480000;
static QueueHandle_t events;

bool lostAudio() {
  i2s_event_t event;
  bool lost = false;
  while (xQueueReceive(events, &event, 0) == pdTRUE)
    lost |= event.type == I2S_EVENT_RX_Q_OVF || event.type == I2S_EVENT_DMA_ERROR;
  return lost;
}

struct PendingClip {
  int16_t *samples;
  uint32_t crc;
  char id[17];
};
static PendingClip pending[4]{};
static unsigned head = 0, queued = 0;

void sendPcm(Print &out, const int16_t *samples, uint32_t crc) {
  out.printf("PCM48 %08lx\n", (unsigned long)crc);
  auto data = reinterpret_cast<const uint8_t *>(samples);
  for (size_t pos=0; pos<countFrames*2;) {
    size_t n = out.write(data+pos, min(size_t(4096),countFrames*2-pos));
    if (!n) return;
    pos += n;
  }
}

void sendLast(Print &out) {
  if (ready) sendPcm(out, pcm, checksum);
  else out.println("ERR EMPTY");
}

void deliver(NetworkClient &client) {
  if (!queued) { client.println("ERR EMPTY"); return; }
  auto &clip = pending[head];
  client.printf("CLIP %s\n", clip.id);
  client.setTimeout(5000);
  char reply;
  if (client.readBytes(&reply,1)!=1) return;
  if (reply=='D') {
    sendPcm(client,clip.samples,clip.crc);
    if (client.readBytes(&reply,1)!=1) return;
  }
  if (reply=='K') {
    head=(head+1)%4;
    --queued;
    client.println("OK");
  }
}

void recordAudio(Print &out, bool local=false) {
  if (local && queued==4) {
    out.println("ERR FULL");
    armed=false;
    return;
  }
  auto &slot = pending[(head+queued)%4];
  if (local && !slot.samples) {
    slot.samples=static_cast<int16_t *>(ps_malloc(countFrames*2));
    if (!slot.samples) { out.println("ERR PSRAM"); return; }
  }
  if (!scratch || !pcm) {
    out.println("ERR PSRAM");
    return;
  }
  // Discard any queued audio from before the trigger.
  int32_t block[512];
  for (int i=0;i<9;i++) {
    size_t bytes=0;
    if (i2s_read(port, block, sizeof(block), &bytes, pdMS_TO_TICKS(100)) != ESP_OK ||
        bytes != sizeof(block)) {
      out.println("ERR I2S");
      return;
    }
  }
  out.println("START");
  lostAudio();
  for (size_t pos = 0; pos < countFrames; pos += 256) {
    size_t bytes = 0;
    if (i2s_read(port, block, sizeof(block), &bytes, pdMS_TO_TICKS(500)) != ESP_OK ||
        bytes != sizeof(block) || lostAudio()) {
      out.println("ERR I2S");
      return;
    }
    for (size_t i = 0; i < 256; ++i)
      scratch[pos+i] = block[2*i] >> 16;
  }
  auto old = pcm;
  pcm = scratch;
  scratch = old;
  auto data = reinterpret_cast<const uint8_t *>(pcm);
  uint32_t crc = 0xffffffffu;
  for (size_t i = 0; i < countFrames * 2; ++i) {
    crc ^= data[i];
    for (int bit = 0; bit < 8; ++bit)
      crc = (crc >> 1) ^ ((crc & 1) ? 0xedb88320u : 0u);
  }
  checksum = ~crc;
  ready = true;
  if (local) {
    memcpy(slot.samples,pcm,countFrames*2);
    slot.crc=checksum;
    snprintf(slot.id,sizeof(slot.id),"%08lx%08lx",(unsigned long)esp_random(),(unsigned long)esp_random());
    ++queued;
    out.println("READY");
  }
  else sendLast(out);
  armed = false;
}

void setup() {
  Serial.begin(460800);
  delay(800);
  pinMode(keyPin, INPUT_PULLUP);
  pinMode(0, INPUT_PULLUP);
  pcm = static_cast<int16_t *>(ps_malloc(countFrames*2));
  scratch = static_cast<int16_t *>(ps_malloc(countFrames*2));
  connectHome();
  networkLed();
  Serial.printf("Flash %u MiB, PSRAM %u MiB\n",
                static_cast<unsigned>(ESP.getFlashChipSize() >> 20),
                static_cast<unsigned>(ESP.getPsramSize() >> 20));
  i2s_config_t cfg{};
  cfg.mode = i2s_mode_t(I2S_MODE_MASTER | I2S_MODE_RX);
  cfg.sample_rate = 48000;
  cfg.bits_per_sample = I2S_BITS_PER_SAMPLE_32BIT;
  cfg.channel_format = I2S_CHANNEL_FMT_RIGHT_LEFT;
  cfg.communication_format = I2S_COMM_FORMAT_STAND_I2S;
  cfg.dma_desc_num = 8;
  cfg.dma_frame_num = 256;
  i2s_pin_config_t pins{};
  pins.mck_io_num = I2S_PIN_NO_CHANGE;
  pins.bck_io_num = 15;
  pins.ws_io_num = 16;
  pins.data_in_num = 17;
  pins.data_out_num = I2S_PIN_NO_CHANGE;
  ESP_ERROR_CHECK(i2s_driver_install(port, &cfg, 32, &events));
  ESP_ERROR_CHECK(i2s_set_pin(port, &pins));
}

void loop() {
  lostAudio();
  serviceNetwork(queued != 0);
  networkLed(queued==4);
  if (trigger()) recordAudio(Serial, true);
  int serialCmd = Serial.available() ? Serial.read() : -1;
  if (serialCmd == 'C') configureHome();
  if (serialCmd == 'R') {
    recordAudio(Serial);
    Serial.flush();
  }
  if (wifiReady) {
    auto client = server.accept();
    if (client) {
      int cmd = authenticatedCommand(client);
      if (cmd == 'R') recordAudio(client);
      else if (cmd == 'G') sendLast(client);
      else if (cmd == 'A') deliver(client);
      else client.println("ERR COMMAND");
      client.stop();
    }
  }
  static int32_t samples[512];
  double energy[2]{};
  size_t frames = 0;
  while (frames < 9600) {
    if (trigger()) {
      recordAudio(Serial, true);
      return;
    }
    size_t bytes = 0;
    esp_err_t err = i2s_read(port, samples, sizeof(samples), &bytes, pdMS_TO_TICKS(500));
    if (err != ESP_OK || !bytes || bytes % 8) {
      Serial.printf("I2S Fehler %d, %u Bytes\n", err, unsigned(bytes));
      delay(500);
      return;
    }
    for (size_t i = 0; i < bytes / 4; ++i) {
      float x = (samples[i] >> 8) / 8388608.0f;
      energy[i % 2] += x * x;
    }
    frames += bytes / 8;
  }
  for (int ch = 0; ch < 2; ++ch) {
    Serial.printf("%c: ", ch ? 'R' : 'L');
    if (energy[ch] == 0) Serial.print("kein Signal  ");
    else Serial.printf("%6.1f dBFS  ", 10 * log10(energy[ch] / frames));
  }
  Serial.println();
}
