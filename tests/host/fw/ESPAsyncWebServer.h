#pragma once
#include <Arduino.h>
#include <map>
enum { HTTP_GET = 1, HTTP_POST = 2 };
enum AwsEventType { WS_EVT_CONNECT, WS_EVT_DISCONNECT, WS_EVT_PONG, WS_EVT_ERROR, WS_EVT_DATA };
enum { WS_TEXT = 1 };
struct AwsFrameInfo { uint8_t final; uint64_t index, len; uint8_t opcode; };
struct AsyncWebParameter { String v; const String& value() const { return v; } };
struct AsyncWebServerRequest {
  int code = 0; std::string body; bool hasPw = false; AsyncWebParameter pw;
  void send(int c, const char*, const char* b) { code = c; body = b; }
  void send(int c, const char*, const uint8_t* b, size_t n) { code = c; body.assign((const char*)b, n); }
  const AsyncWebParameter* getParam(const char* n) { return hasPw && !strcmp(n, "pw") ? &pw : nullptr; }
};
struct AsyncWebSocketClient {
  std::vector<std::string> got;
  void setCloseClientOnQueueFull(bool) {}
  void text(const String& s) { got.push_back(s.c_str()); }
  IPAddress remoteIP() { return IPAddress(0x0204A8C0); }
};
struct AsyncWebSocket;
typedef std::function<void(AsyncWebSocket*, AsyncWebSocketClient*, AwsEventType, void*, uint8_t*, size_t)> AwsHandler;
struct AsyncWebSocket {
  int clients = 0; std::vector<std::string> sent; AwsHandler fn;
  AsyncWebSocket(const char*) {}
  int count() { return clients; }
  void textAll(const String& s) { if (clients) sent.push_back(s.c_str()); }
  bool availableForWriteAll() { return true; }
  void onEvent(AwsHandler f) { fn = f; }
  void cleanupClients() {}
  void closeAll() { clients = 0; }
};
typedef std::function<void(AsyncWebServerRequest*)> ReqFn;
typedef std::function<void(AsyncWebServerRequest*, const String&, size_t, uint8_t*, size_t, bool)> UpFn;
struct AsyncWebServer {
  std::map<std::string, ReqFn> req; std::map<std::string, UpFn> up; bool started = false;
  AsyncWebServer(int) {}
  void addHandler(AsyncWebSocket*) {}
  void on(const char* p, int, ReqFn f) { req[p] = f; }
  void on(const char* p, int, ReqFn f, UpFn u) { req[p] = f; up[p] = u; }
  void begin() { started = true; }
};
