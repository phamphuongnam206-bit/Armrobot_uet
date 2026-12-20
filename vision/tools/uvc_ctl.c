#include <CoreFoundation/CoreFoundation.h>
#include <IOKit/IOCFPlugIn.h>
#include <IOKit/IOKitLib.h>
#include <IOKit/usb/IOUSBLib.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef IOUSBDeviceInterface **Dev;

enum { CT = 0, PU = 1 };
enum { SET_CUR = 0x01, GET_CUR = 0x81, GET_MIN = 0x82, GET_MAX = 0x83, GET_DEF = 0x87 };

typedef struct {
  const char *name;
  int unit, sel, len, bit, sign;
} Ctl;

static const Ctl CTLS[] = {
    {"ae_mode", CT, 0x02, 1, 1, 0},    {"exposure", CT, 0x04, 4, 3, 0}, {"brightness", PU, 0x02, 2, 0, 1},
    {"contrast", PU, 0x03, 2, 1, 1},   {"saturation", PU, 0x07, 2, 3, 1}, {"gamma", PU, 0x09, 2, 5, 0},
    {"backlight", PU, 0x01, 2, 8, 0},  {"gain", PU, 0x04, 2, 9, 0},
};

typedef struct {
  Dev d;
  int vc, id[2];
  uint32_t bits[2];
} Cam;

static io_service_t find(int vid, int pid) {
  const char *classes[] = {"IOUSBHostDevice", kIOUSBDeviceClassName};
  for (int c = 0; c < 2; c++) {
    CFMutableDictionaryRef m = IOServiceMatching(classes[c]);
    CFNumberRef v = CFNumberCreate(NULL, kCFNumberIntType, &vid), p = CFNumberCreate(NULL, kCFNumberIntType, &pid);
    CFDictionarySetValue(m, CFSTR(kUSBVendorID), v);
    CFDictionarySetValue(m, CFSTR(kUSBProductID), p);
    CFRelease(v);
    CFRelease(p);
    io_service_t s = IOServiceGetMatchingService(kIOMainPortDefault, m);
    if (s) return s;
  }
  return 0;
}

static Dev open_dev(io_service_t s) {
  IOCFPlugInInterface **plug = NULL;
  SInt32 score;
  if (IOCreatePlugInInterfaceForService(s, kIOUSBDeviceUserClientTypeID, kIOCFPlugInInterfaceID, &plug, &score) ||
      !plug)
    return NULL;
  Dev d = NULL;
  (*plug)->QueryInterface(plug, CFUUIDGetUUIDBytes(kIOUSBDeviceInterfaceID), (LPVOID *)&d);
  (*plug)->Release(plug);
  return d;
}

static int parse(Cam *c) {
  IOUSBConfigurationDescriptorPtr cfg;
  IOReturn e = (*c->d)->GetConfigurationDescriptorPtr(c->d, 0, &cfg);
  if (e) return e;
  uint8_t *p = (uint8_t *)cfg;
  int total = USBToHostWord(cfg->wTotalLength), cls = 0, sub = 0;
  c->vc = c->id[CT] = c->id[PU] = -1;
  for (int i = 0; i + 2 <= total && p[i] >= 2; i += p[i]) {
    if (p[i + 1] == 0x04) {
      cls = p[i + 5];
      sub = p[i + 6];
      if (cls == 0x0E && sub == 0x01 && c->vc < 0) c->vc = p[i + 2];
    } else if (p[i + 1] == 0x24 && cls == 0x0E && sub == 0x01) {
      if (p[i + 2] == 0x02 && (p[i + 4] | p[i + 5] << 8) == 0x0201) {
        c->id[CT] = p[i + 3];
        for (int k = 0; k < p[i + 14] && k < 4; k++) c->bits[CT] |= (uint32_t)p[i + 15 + k] << (8 * k);
      } else if (p[i + 2] == 0x05) {
        c->id[PU] = p[i + 3];
        for (int k = 0; k < p[i + 7] && k < 4; k++) c->bits[PU] |= (uint32_t)p[i + 8 + k] << (8 * k);
      }
    }
  }
  return c->vc < 0;
}

static IOReturn req(Cam *c, const Ctl *t, int code, long *val) {
  uint8_t buf[4] = {0};
  IOUSBDevRequest r;
  int in = code != SET_CUR;
  if (!in)
    for (int k = 0; k < t->len; k++) buf[k] = (*val >> (8 * k)) & 0xFF;
  r.bmRequestType = in ? 0xA1 : 0x21;
  r.bRequest = code;
  r.wValue = t->sel << 8;
  r.wIndex = (c->id[t->unit] << 8) | c->vc;
  r.wLength = t->len;
  r.pData = buf;
  r.wLenDone = 0;
  IOReturn e = (*c->d)->DeviceRequest(c->d, &r);
  if (e == kIOReturnNotOpen && (*c->d)->USBDeviceOpen(c->d) == kIOReturnSuccess) e = (*c->d)->DeviceRequest(c->d, &r);
  if (e || !in) return e;
  long v = 0;
  for (int k = 0; k < t->len; k++) v |= (long)buf[k] << (8 * k);
  if (t->sign && t->len == 2) v = (int16_t)v;
  *val = v;
  return 0;
}

static const Ctl *lookup(const char *n) {
  for (size_t i = 0; i < sizeof(CTLS) / sizeof(CTLS[0]); i++)
    if (!strcmp(CTLS[i].name, n)) return &CTLS[i];
  return NULL;
}

static int supported(Cam *c, const Ctl *t) { return c->id[t->unit] >= 0 && (c->bits[t->unit] >> t->bit & 1); }

int main(int argc, char **argv) {
  int vid = 0x4c4a, pid = 0x4a55, i = 1;
  for (; i + 1 < argc && argv[i][0] == '-'; i += 2) {
    if (!strcmp(argv[i], "--vid")) vid = (int)strtol(argv[i + 1], NULL, 0);
    else if (!strcmp(argv[i], "--pid")) pid = (int)strtol(argv[i + 1], NULL, 0);
  }
  io_service_t s = find(vid, pid);
  if (!s) {
    printf("LOI: khong thay camera %04x:%04x\n", vid, pid);
    return 2;
  }
  Cam c = {0};
  c.d = open_dev(s);
  IOObjectRelease(s);
  if (!c.d) {
    printf("LOI: khong mo duoc camera\n");
    return 2;
  }
  if (parse(&c)) {
    printf("LOI: khong doc duoc mo ta UVC\n");
    return 2;
  }
  int bad = 0;
  if (i >= argc) {
    printf("camera %04x:%04x | VC %d | CT %d (bits %x) | PU %d (bits %x)\n", vid, pid, c.vc, c.id[CT], c.bits[CT],
           c.id[PU], c.bits[PU]);
    for (size_t k = 0; k < sizeof(CTLS) / sizeof(CTLS[0]); k++) {
      const Ctl *t = &CTLS[k];
      if (!supported(&c, t)) continue;
      long cur = 0, lo = 0, hi = 0, def = 0;
      IOReturn e = req(&c, t, GET_CUR, &cur);
      if (e) {
        printf("%-11s LOI 0x%x\n", t->name, e);
        bad = 1;
        continue;
      }
      if (t->sel != 0x02 || t->unit != CT) {
        req(&c, t, GET_MIN, &lo);
        req(&c, t, GET_MAX, &hi);
      }
      req(&c, t, GET_DEF, &def);
      printf("%-11s hien %ld  min %ld  max %ld  goc %ld\n", t->name, cur, lo, hi, def);
    }
  }
  for (; i + 1 < argc; i += 2) {
    const Ctl *t = lookup(argv[i]);
    if (!t || !supported(&c, t)) {
      printf("LOI: camera khong co '%s'\n", argv[i]);
      bad = 1;
      continue;
    }
    long v = strtol(argv[i + 1], NULL, 0), back = 0;
    IOReturn e = req(&c, t, SET_CUR, &v);
    req(&c, t, GET_CUR, &back);
    printf("%s = %ld -> %s, doc lai %ld\n", t->name, v, e ? "LOI" : "OK", back);
    if (e) bad = 1;
  }
  (*c.d)->USBDeviceClose(c.d);
  (*c.d)->Release(c.d);
  return bad;
}
