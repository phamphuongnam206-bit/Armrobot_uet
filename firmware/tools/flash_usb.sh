#!/bin/zsh
HERE=${0:A:h}
FW=${HERE:h}
PIO=~/.platformio/penv/bin/pio
PY=~/.platformio/penv/bin/python
WAIT=${1:-600}

find_port() {
  local ports=(/dev/cu.usbserial*(N) /dev/cu.wchusbserial*(N) /dev/cu.SLAB_USBtoUART*(N) /dev/cu.usbmodem*(N))
  print -r -- ${ports[1]}
}

port=$(find_port)
if [[ -z $port ]]; then
  echo "Cho cam ESP32 vao Mac (toi da $WAIT giay)..."
  for i in {1..$WAIT}; do
    sleep 1
    port=$(find_port)
    [[ -n $port ]] && break
  done
fi
if [[ -z $port ]]; then
  echo "KHONG THAY ESP32: kiem tra cap USB co truyen du lieu, thu cam thang vao Mac"
  exit 1
fi
echo "Thay ESP32 o $port"
sleep 2
cd $FW
if ! $PIO run -t upload --upload-port $port; then
  echo "NAP LOI"
  exit 1
fi
echo "== Log khoi dong (12 giay)"
$PY - $port <<'PY'
import sys
import time

import serial

s = serial.Serial(sys.argv[1], 115200, timeout=0.2)
s.setDTR(False)
s.setRTS(True)
time.sleep(0.1)
s.setRTS(False)
end = time.time() + 12
while time.time() < end:
    line = s.readline()
    if line:
        print(line.decode(errors="replace").rstrip())
PY
echo "NAP XONG"
