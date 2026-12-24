#pragma once
#include <Arduino.h>
struct wifi_sta_info_t { int8_t rssi; };
struct wifi_sta_list_t { wifi_sta_info_t sta[10]; int num; };
inline esp_err_t esp_wifi_ap_get_sta_list(wifi_sta_list_t* l) { l->num = 1; l->sta[0].rssi = -50; return ESP_OK; }
