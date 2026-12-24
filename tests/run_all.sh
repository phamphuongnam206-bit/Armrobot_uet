#!/bin/zsh
HERE=${0:A:h}
ROOT=${HERE:h}
OUT=$HERE/.out
EDGE="/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"
what=${1:-all}
mkdir -p $OUT
bad=0
show() {
  printf "%-16s %s\n" "$1" "$2"
  [[ "$2" == *"TAT CA DAT"* ]] || bad=$((bad + 1))
}

if [[ $what == all || $what == host ]]; then
  echo "== Test C++ tren Mac (firmware/src)"
  for t in pca_test motion_test smooth_test kin_test comp_test floor_test ota_test go_test idle_test main_test; do
    fw=(); [[ $t == main_test ]] && fw=(-I$HERE/host/fw)
    if clang++ -std=gnu++11 -O2 -w $fw -I$HERE/host/stub -I$ROOT/firmware/src $HERE/host/$t.cpp -o $OUT/$t 2>$OUT/$t.err; then
      show $t "$($OUT/$t | grep 'KET QUA' | tail -1)"
    else
      show $t "LOI BIEN DICH (xem tests/.out/$t.err)"
    fi
  done
fi

if [[ $what == all || $what == tools ]]; then
  PYT=~/.platformio/penv/bin/python
  if [[ ! -x $PYT ]]; then
    echo "== Bo qua test cong cu: chua co PlatformIO"
  else
    echo "== Test cong cu tren Mac (firmware/tools)"
    for t in $HERE/tools/*_test.py; do
      show ${t:t:r} "$($PYT $t | grep 'KET QUA' | tail -1)"
    done
  fi
fi

if [[ $what == all || $what == vision ]]; then
  PY=$ROOT/venv/bin/python
  if [[ ! -x $PY ]]; then
    echo "== Bo qua test vision: chua co venv"
  else
    echo "== Test vision (Python, OpenCV)"
    for t in $HERE/vision/*_test.py; do
      show ${t:t:r} "$($PY $t | grep 'KET QUA' | tail -1)"
    done
    show "white_cycle #2" "$($PY $HERE/vision/white_cycle_test.py 1 | grep 'KET QUA' | tail -1)"
  fi
fi

if [[ $what == all || $what == web ]]; then
  if [[ ! -x "$EDGE" ]]; then
    echo "== Bo qua test web: khong thay Microsoft Edge"
  else
    echo "== Test trang web (Edge chay ngam)"
    python3 $ROOT/firmware/tools/make_preview.py >/dev/null
    for spec in "harness 1" "feat 2" "comp 3" "newfeat 3" "pulse 2"; do
      set -- ${=spec}
      rm -rf $OUT/prof_$1
      for k in {1..$2}; do
        h=""; (( k > 1 )) && h="#$k"
        show "$1 #$k" "$($HERE/web/sim.sh $1.js "$h" | grep 'KET QUA' | tail -1)"
      done
    done
    echo "== Test trang that voi ESP32 gia (khoang 3 phut)"
    show "real" "$(python3 $HERE/web/mock.py $HERE/web/real.js 150 | grep 'KET QUA' | tail -1)"
    show "bg" "$(THROTTLE=1 python3 $HERE/web/mock.py $HERE/web/bg.js 60 | grep 'KET QUA' | tail -1)"
    rm -rf $OUT/prof_*
  fi
fi

echo
if (( bad )); then echo "CO $bad MUC LOI"; exit 1; fi
echo "TAT CA DAT"
