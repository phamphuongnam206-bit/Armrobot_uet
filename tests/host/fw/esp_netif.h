#pragma once
#include "esp_wifi.h"
struct esp_netif_sta_info_t { struct { uint32_t addr; } ip; };
struct esp_netif_sta_list_t { esp_netif_sta_info_t sta[10]; int num; };
inline esp_err_t esp_netif_get_sta_list(const wifi_sta_list_t*, esp_netif_sta_list_t* l) { l->num = 1; l->sta[0].ip.addr = 0x0204A8C0; return ESP_OK; }
