#!/bin/zsh
HERE=${0:A:h}
FW=${HERE:h}
HOST=${OTA_HOST:-192.168.4.1}
PW=${OTA_PW:-2712}
AP=${OTA_AP:-RobotArm}
AP_PW=${OTA_AP_PW:-12345678}
IFACE=${OTA_IFACE:-en0}
WAIT=${OTA_WAIT:-45}
SWITCH=0
if [[ $1 == --doi-wifi ]]; then
  SWITCH=1
  shift
fi
BIN=${1:-$FW/.pio/build/esp32s3/firmware.bin}

if [[ ! -f $BIN ]]; then
  echo "KHONG THAY FILE $BIN"
  exit 1
fi
if [[ $(head -c 1 $BIN | xxd -p) != e9 ]]; then
  echo "FILE KHONG PHAI FIRMWARE ESP32: $BIN"
  exit 1
fi
want=$(LC_ALL=C strings $BIN | grep -E '^[A-Z][a-z]{2} [ 0-9][0-9] [0-9]{4} [0-9]{2}:[0-9]{2}:[0-9]{2}$' | head -1)
chip_name() {
  case $1 in
    0) print "ESP32 thuong" ;;
    9) print "ESP32-S3" ;;
    *) print "chip $1" ;;
  esac
}
b12=$(xxd -s 12 -l 1 -p $BIN)
b13=$(xxd -s 13 -l 1 -p $BIN)
chip=$(( 0x${b12:-00} + 256 * 0x${b13:-00} ))
echo "File nap: $BIN ($(( $(stat -f %z $BIN) / 1024 )) KB, build ${want:-?}, cho $(chip_name $chip))"

home=""
on_ap() {
  local ip=$(ipconfig getifaddr $IFACE 2>/dev/null)
  [[ $ip == 192.168.4.* ]]
}
join_ap() {
  on_ap && return 0
  networksetup -setairportnetwork $IFACE "$AP" "$AP_PW" >/dev/null 2>&1
  for i in {1..20}; do
    on_ap && return 0
    sleep 1
  done
  return 1
}
go_home() {
  (( SWITCH )) || return 0
  [[ -z $home ]] && return 0
  echo "Chuyen WiFi ve $home ..."
  networksetup -setairportnetwork $IFACE "$home" >/dev/null 2>&1
  for i in {1..25}; do
    local ip=$(ipconfig getifaddr $IFACE 2>/dev/null)
    if [[ -n $ip && $ip != 192.168.4.* ]]; then
      echo "Da ve mang $home ($ip)"
      return 0
    fi
    sleep 1
  done
  networksetup -setairportpower $IFACE off
  sleep 2
  networksetup -setairportpower $IFACE on
  for i in {1..30}; do
    local ip=$(ipconfig getifaddr $IFACE 2>/dev/null)
    if [[ -n $ip && $ip != 192.168.4.* ]]; then
      echo "Da ve mang nha ($ip)"
      return 0
    fi
    sleep 1
  done
  echo "CANH BAO: Mac chua ve mang nha, hay tu chon WiFi $home"
}
trap go_home EXIT

if (( SWITCH )); then
  home=${OTA_HOME:-$(networksetup -listpreferredwirelessnetworks $IFACE | sed 1d | sed 's/^[[:space:]]*//' | grep -vx "$AP" | head -1)}
  echo "Mang nha: $home. Chuyen WiFi sang $AP ..."
  if ! join_ap; then
    echo "KHONG VAO DUOC WIFI $AP"
    exit 1
  fi
fi

for i in {1..20}; do
  curl -s -m 2 -o /dev/null "http://$HOST/" && break
  if (( i == 20 )); then
    echo "KHONG THAY ESP32 O $HOST: kiem tra Mac da vao WiFi $AP chua"
    exit 1
  fi
  sleep 1
done
tmp=$(mktemp)
code=$(curl -s -m 3 -o $tmp -w "%{http_code}" "http://$HOST/build")
before=""
[[ $code == 200 ]] && before=$(cat $tmp)
echo "ESP32 dang chay build: ${before:-(ban cu, chua co /build)}"

code=$(curl -s -m 5 -o $tmp -w "%{http_code}" "http://$HOST/ota?pw=$PW")
msg=$(cat $tmp)
case $code in
  200) ;;
  403) echo "SAI MAT KHAU NAP (con $msg lan thu)"; rm -f $tmp; exit 1 ;;
  423) echo "DANG BI KHOA NAP: thu lai sau $msg giay"; rm -f $tmp; exit 1 ;;
  409) echo "TAY DANG CHAY / DANG PHAT LAI / DUNG KHAN: cho tay dung yen roi nap lai ($msg)"; rm -f $tmp; exit 1 ;;
  *) echo "ESP32 TU CHOI NAP: HTTP $code $msg"; rm -f $tmp; exit 1 ;;
esac

echo "Dang gui file ..."
code=$(curl -s -m 240 -o $tmp -w "%{http_code}" -F "firmware=@$BIN;filename=firmware.bin" "http://$HOST/update?pw=$PW")
msg=$(cat $tmp)
if [[ $code == 400 && $msg == chip ]]; then
  echo "FILE BUILD CHO CHIP KHAC: file nay cho $(chip_name $chip), board khong phai loai do (ESP32 van chay ban cu)"
  rm -f $tmp
  exit 1
fi
if [[ $code != 200 ]]; then
  echo "NAP LOI: HTTP $code $msg (ESP32 van chay ban cu)"
  rm -f $tmp
  exit 1
fi
echo "Da gui xong. ESP32 dang khoi dong lai ..."
sleep 3
end=$(( SECONDS + WAIT ))
now=""
while (( SECONDS < end )); do
  (( SWITCH )) && ! on_ap && join_ap
  code=$(curl -s -m 2 -o $tmp -w "%{http_code}" "http://$HOST/build")
  if [[ $code == 200 ]]; then
    now=$(cat $tmp)
    if [[ -n $want && $now == $want ]] || [[ -z $want && $now != $before ]]; then
      echo "DA CHAY BAN MOI (build $now)"
      rm -f $tmp
      exit 0
    fi
  fi
  sleep 1
done
rm -f $tmp
echo "CHUA XAC NHAN DUOC BAN MOI sau $WAIT giay (build doc duoc: ${now:-khong doc duoc}). Mo http://$HOST tab Cap nhat de xem."
exit 1
