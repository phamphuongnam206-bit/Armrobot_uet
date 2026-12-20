#!/bin/zsh
EDGE="/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"
HERE=${0:A:h}
ROOT=${HERE:h:h}
OUT=$ROOT/tests/.out
mkdir -p $OUT
name=${1:t:r}
python3 - "$HERE/${1:t}" "$OUT/page_$name.html" "$ROOT/docs/web_preview.html" <<'PY'
import re, sys, pathlib
pre = pathlib.Path(sys.argv[3]).read_text(encoding="utf-8")
pre, n = re.subn(r'"zero": \[[^\]]*\], "dir": \[[^\]]*\]', '"zero": [0.0, 90.0, 90.0], "dir": [1.0, 1.0, 1.0]', pre, count=1)
assert n == 1
js = pathlib.Path(sys.argv[1]).read_text(encoding="utf-8")
assert pre.rstrip().endswith("</body></html>")
pathlib.Path(sys.argv[2]).write_text(pre.rstrip()[:-len("</body></html>")] + js + "\n</body></html>", encoding="utf-8")
PY
"$EDGE" --headless=new --disable-gpu --no-first-run --user-data-dir=$OUT/prof_$name --virtual-time-budget=${VTB:-180000} --dump-dom "file://$OUT/page_$name.html$2" 2>/dev/null | python3 -c '
import sys,re,html
d=sys.stdin.read(); m=re.search(r"<pre id=\"out\">(.*?)</pre>",d,re.S)
print(html.unescape(m.group(1)) if m else "KHONG CO KET QUA\n"+d[-800:])'
