#pragma once
#include <Preferences.h>
#include <NetworkUdp.h>
#include <mbedtls/md.h>
#include <esp_random.h>

static NetworkUDP discovery;
static bool joining;
static uint32_t joinStart;
struct HomeNetwork { char ssid[33]; char password[64]; };

void startService(bool home) {
  server.begin();
  discovery.begin(48322);
  wifiReady = true;
  Serial.print(home ? "HOME " : "HOTSPOT ");
  Serial.println(home ? WiFi.localIP() : WiFi.softAPIP());
}

void hotspot() {
  joining = false;
  WiFi.setAutoReconnect(false);
  WiFi.mode(WIFI_AP);
  if (WiFi.softAP("Acoustic-HW678", ANALYZER_PASSWORD)) startService(false);
  else Serial.println("ERR WLAN");
}

void connectHome() {
  HomeNetwork config{};
  Preferences prefs;
  WiFi.persistent(false);
  if (prefs.begin("analyzer", true)) {
    if (prefs.getBytes("home", &config, sizeof(config)) != sizeof(config)) config = {};
    prefs.end();
  }
  if (!config.ssid[0]) { hotspot(); return; }
  WiFi.mode(WIFI_STA);
  WiFi.setAutoReconnect(true);
  WiFi.begin(config.ssid, config.password);
  joining = true;
  joinStart = millis();
}

// USB only. Acknowledge before receiving any credentials.
void configureHome() {
  Serial.println("CONFIG READY");
  uint8_t sizes[2];
  HomeNetwork config{};
  if (Serial.readBytes(sizes, 2)!=2 || !sizes[0] || sizes[0]>32 ||
      sizes[1]<8 || sizes[1]>63 ||
      Serial.readBytes(config.ssid,sizes[0])!=sizes[0] ||
      Serial.readBytes(config.password,sizes[1])!=sizes[1]) {
    Serial.println("CONFIG ERROR");
    return;
  }
  Preferences prefs;
  if (!prefs.begin("analyzer",false) ||
      prefs.putBytes("home",&config,sizeof(config))!=sizeof(config)) {
    Serial.println("CONFIG ERROR");
    return;
  }
  prefs.end();
  Serial.println("CONFIG SAVED");
  Serial.flush();
  delay(100);
  ESP.restart();
}

void serviceNetwork(bool pendingAudio) {
  if (joining) {
    if (WiFi.status()==WL_CONNECTED && WiFi.localIP()!=IPAddress(0,0,0,0)) {
      joining=false;
      startService(true);
    } else if (millis()-joinStart>=15000) hotspot();
  }
  if (!wifiReady || !discovery.parsePacket()) return;
  char query[16]={};
  int len=discovery.read(reinterpret_cast<uint8_t*>(query),sizeof(query));
  bool poll = len==11 && !memcmp(query,"HW678-POLL?",11);
  if (poll || (len==11 && !memcmp(query,"HW678-FIND?",11))) {
    discovery.beginPacket(discovery.remoteIP(),discovery.remotePort());
    discovery.print(poll ? (pendingAudio ? "HW678-PENDING" : "HW678-IDLE") : "HW678-AUDIO");
    discovery.endPacket();
  }
}

int authenticatedCommand(NetworkClient &client) {
  uint8_t msg[17], signature[32], expected[32];
  esp_fill_random(msg,16);
  client.setTimeout(1500);
  if (client.write(msg,16)!=16 || client.readBytes(msg+16,1)!=1 ||
      client.readBytes(signature,32)!=32) return -1;
  auto md=mbedtls_md_info_from_type(MBEDTLS_MD_SHA256);
  if (!md || mbedtls_md_hmac(md,(const unsigned char*)ANALYZER_PASSWORD,
       strlen(ANALYZER_PASSWORD),msg,sizeof(msg),expected)!=0) return -1;
  unsigned diff=0;
  for (size_t i=0;i<32;i++) diff|=signature[i]^expected[i];
  return diff ? -1 : msg[16];
}
