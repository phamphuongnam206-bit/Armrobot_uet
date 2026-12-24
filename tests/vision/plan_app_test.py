import html
import json
import math
import pathlib
import re
import socket
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
from fakebase import FakeLink, Real
from scene3d import Scene, cv2, lay, load, solve
from dims import SLOT_X, SLOT_Y
import app
from basectl import BaseFollow

EDGE = "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"
fail = 0


def check(cond, msg):
    global fail
    if not cond:
        fail += 1
        print("  FAIL:", msg)


img = load("2026-12-20_nen_trong.png")
mk, found, cam = solve(img)
sc = Scene(img, cam, 3, light=(0.4, 0.5))
khit = sc.tray("khit", -150, 30, 80, full=("luc_giac",))
rong = sc.tray("rong", 125, 45, 250)
sc.add("tru_vuong", -75, 100, 20)
sc.add("cau", 45, 110)
sc.add("tam_giac", -90, -60, 40)
tmp = pathlib.Path(tempfile.mkdtemp())
pic = sc.draw()
cv2.imwrite(str(tmp / "scene.png"), pic)
(tmp / "config.json").write_text(json.dumps({"seg_mode": "model", "base_follow": True, "exposure": 5000}))


def slot(t, s):
    return cam.table(lay(t["p"], np.array([[SLOT_X[s], SLOT_Y[t["kind"]][s]]]))[0])


page = (ROOT / "vision" / "web.html").read_text(encoding="utf-8")
js = """<script>
(async()=>{
const out=[];let bad=0;
const ok=(c,m)=>{out.push((c?'  ok   ':'  FAIL ')+m);if(!c)bad++};
const clock=async()=>Date.parse((await fetch('/api/state',{cache:'no-store'})).headers.get('Date'));
const until=async(f,sec=20)=>{const t=await clock();for(;;){try{if(f())return true}catch(e){}if(await clock()-t>sec*1000)return false;await new Promise(r=>setTimeout(r,60))}};
const see=id=>$(id).offsetParent!==null;
$('img').onerror=null;$('img').src='';
try{
 ok(await until(()=>S&&S.decision&&S.decision.ready),'co quyet dinh san sang');
 await until(()=>$('planS').textContent==='Sẵn sàng');
 ok(see('cardPlan')&&$('planS').textContent==='Sẵn sàng','the Quyet dinh hien: '+$('planS').textContent);
 ok(/^Gắp (trụ vuông|tam giác|quả cầu) → ô (trụ vuông|tam giác|quả cầu) \\(khay khít\\)$/.test($('planM').textContent),$('planM').textContent);
 const rows=[...$('planB').children];
 ok(rows.length===2&&rows.every(r=>r.children.length===5),'bang co dong vat va dong o khay');
 ok($('planN').textContent.includes('Tiếp theo'),'co danh sach tiep theo: '+$('planN').textContent);
 ok($('seg').value==='model','che do dang chon: '+$('seg').value);
 ok(S.table&&!S.table.light&&$('segNote').textContent.startsWith('Đang nhận: nền tối'),'bao dang nhan nen toi');
 ok(!see('minBox')&&!see('emptyRow'),'an o co vat nho nhat va nut xac nhan khay rong');
 ok($('trayState').textContent.includes('Khay khít: đã khớp đủ 5 ô')&&$('trayState').textContent.includes('đã có: lục giác'),'dong khay: '+$('trayState').textContent);
 ok($('posH').textContent==='Tâm (mm)'&&$('objs').children.length===3,'bang vat tinh theo mm, '+$('objs').children.length+' vat');
 ok(see('aimBox')&&!see('bDir')&&!see('bFlipL')&&!$('bFollow').checked,'the Dieu khien de dung kieu moi, tu quay dang tat');
 ok($('aimB').children.length===2&&/µs \\(\\d+°\\)/.test($('aimB').textContent)&&!$('aimB').textContent.includes('–'),'bang xung de: '+[...$('aimB').children].map(r=>[...r.children].map(c=>c.textContent).join(' | ')).join(' ; '));
 ok(/^Quay tới vật /.test($('aPick').textContent)&&/^Quay tới ô /.test($('aPlace').textContent)&&!$('aPlace').textContent.includes('('),$('aPick').textContent+' / '+$('aPlace').textContent);
 $('aPick').click();
 ok(await until(()=>/^Đế quay tới vật .* µs/.test($('msg').textContent)),'bam Quay toi vat: '+$('msg').textContent);
 const u0=S.aim.us;ok($('aUs').textContent.startsWith(u0+' µs'),'dang hien '+$('aUs').textContent);
 document.querySelector('#nud [data-n="10"]').click();
 ok(await until(()=>S.aim.us===u0+10&&$('aUs').textContent.startsWith((u0+10)+' µs')),'nhich +10: '+$('aUs').textContent);
 ok($('bNote').textContent.includes('Đã lưu 5 điểm, lệch trung bình')&&$('bNote').textContent.includes('Đang nhắm: vật'),$('bNote').textContent);
 $('aDrop').click();
 ok(await until(()=>S.aim.n===4&&$('bNote').textContent.includes('Đã lưu 4 điểm. Dời vật')),'xoa diem cuoi: '+$('bNote').textContent);
 $('ttype').value='rong';$('ttype').dispatchEvent(new Event('change',{bubbles:true}));
 ok(await until(()=>$('planM').textContent.includes('khay rộng')),'chon khay rong: '+$('planM').textContent);
 $('ttype').value='auto';$('ttype').dispatchEvent(new Event('change',{bubbles:true}));
 ok(await until(()=>$('planM').textContent.includes('khay khít')),'ve tu chon: '+$('planM').textContent);
 $('seg').value='dark';$('seg').dispatchEvent(new Event('change',{bubbles:true}));
 ok(await until(()=>!see('cardPlan')&&see('minBox')&&!see('aimBox')&&see('bDir')&&see('bFlipL')),'che do khac thi an the Quyet dinh, the de ve kieu cu');
 $('seg').value='model';$('seg').dispatchEvent(new Event('change',{bubbles:true}));
 ok(await until(()=>see('cardPlan')),'ve lai che do khop khoi');
}catch(e){ok(false,'loi: '+e.message)}
const p=document.createElement('pre');p.id='out';p.textContent=out.join('\\n')+'\\n\\nKET QUA: '+(bad?bad+' LOI':'TAT CA DAT');document.body.appendChild(p);
})();
</script>
"""
(tmp / "page.html").write_text(page.replace("</body>", js + "</body>"), encoding="utf-8")
s = socket.socket()
s.bind(("127.0.0.1", 0))
port = s.getsockname()[1]
s.close()
BASE = f"http://127.0.0.1:{port}"
boot = (f"import sys, pathlib; sys.path[:0] = [{str(ROOT / 'vision')!r}, {str(HERE)!r}]; import app, basectl, fakebase; "
        f"link = fakebase.FakeLink(); app.BaseFollow = lambda: basectl.BaseFollow(opener=lambda: link); "
        f"app.PAGE_PATH = pathlib.Path({str(tmp / 'page.html')!r}); "
        f"sys.argv = ['app', '--image', {str(tmp / 'scene.png')!r}, '--data', {str(tmp / 'data')!r}, "
        f"'--config', {str(tmp / 'config.json')!r}, '--port', '{port}']; app.main()")


def state():
    return json.loads(urllib.request.urlopen(BASE + "/api/state", timeout=5).read())


def put(**kw):
    urllib.request.urlopen(BASE + "/api/set?" + urllib.parse.urlencode(kw), timeout=5).read()


def wait(test, sec=12.0):
    st, end = None, time.time() + sec
    while time.time() < end:
        try:
            st = state()
            if test(st):
                return st
        except OSError:
            pass
        time.sleep(0.1)
    return st


def near(a, b, lim, what):
    d = math.hypot(a[0] - b[0], a[1] - b[1])
    check(d < lim, f"{what}: lech {d:.2f} mm")
    return d


AXIS_PX = (922.8, 994.3)
axis = cam.table(cam.lift([AXIS_PX], 65.0))[0]
real = Real(axis + [6.0, -4.0], 100.0, 9.3, 1.008)
rows = [[*real.spot(a, r), real.pulse(real.spot(a, r))[0]] for a, r in ((-60, 160), (-20, 230), (10, 150), (40, 220), (65, 170))]
link = FakeLink()
app.BaseFollow = lambda: BaseFollow(opener=lambda: link)

print("== 0. mac dinh khong gui lenh nao cho tay; bat tu quay thi chi quay de toi vat da chon, dung 1 lan")
cfg = dict(app.DEFAULT_CFG, seg_mode="model", base_follow=True, aim={"axis": axis.tolist(), "rows": rows})
eng = app.Engine(cfg, tmp / "d0", image=pic, cfg_path=tmp / "c0.json")
check(eng.cfg["base_follow"] is False, "vao che do khop khoi phai tat tu quay")
eng.fake = False
for _ in range(12):
    eng.step(pic, None)
    time.sleep(0.1)
d = eng.decision
check(d["pick"] is not None and d["ready"], f"{d['msg']}")
check(not link.sent, f"tu gui lenh cho tay: {link.sent}")
ok, msg = eng.aim_cmd({"act": "follow", "on": "1"})
check(ok and eng.cfg["base_follow"], msg)
for _ in range(25):
    eng.step(pic, None)
    time.sleep(0.05)
want, far = real.pulse(eng.decision["pick"]["mm"])
check(len(link.sent) == 1 and link.sent[0].startswith("u0 "), f"tu quay phai gui dung 1 lenh cho de: {link.sent}")
check(math.radians(abs(link.us - want) * 180 / 2530) * far < 1.5, f"tu quay toi {link.us}, dung la {want:.0f}")
ok, msg = eng.aim_cmd({"act": "place"})
want, far = real.pulse(slot(khit, eng.decision["pick"]["shape"]))
check(ok and math.radians(abs(link.us - want) * 180 / 2530) * far < 1.5, f"quay toi o: {msg}, dung la {want:.0f}")
check(eng.cfg["base_follow"] is False, "bam quay toi o phai tat tu quay")
n = len(link.sent)
for _ in range(10):
    eng.step(pic, None)
check(len(link.sent) == n and all(c.startswith("u0 ") for c in link.sent), f"dang o o khay ma tu quay di: {link.sent}")

proc = subprocess.Popen([sys.executable, "-c", boot], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
try:
    print("== 1. quyet dinh qua /api/state")
    st = wait(lambda v: v.get("decision") and v["decision"]["ready"])
    d = st["decision"]
    check(bool(d and d["ready"]), f"chua san sang: {d and d['msg']}")
    if d and d["pick"]:
        it = next(i for i in sc.items if i["shape"] == d["pick"]["shape"] and not i["inside"])
        a = near(d["pick"]["mm"], it["mm"], 0.8, "tam vat")
        b = near(d["place"]["mm"], slot(khit, d["pick"]["shape"]), 0.6, "tam o")
        check(d["place"]["tray"] == "khit" and d["place"]["slot"] == d["pick"]["shape"], f"o {d['place']}")
        want = min((i for i in sc.items if not i["inside"]), key=lambda i: np.linalg.norm(i["mm"] - slot(khit, i["shape"])))
        check(d["pick"]["shape"] == want["shape"], f"phai chon {want['shape']}, dang chon {d['pick']['shape']}")
        check(len(d["next"]) == 2, f"con 2 vat nua: {d['next']}")
        print(f"  {d['pick']['name']} -> {d['place']['tray_name']}, tam vat lech {a:.2f} mm, tam o lech {b:.2f} mm")
    check(sorted(o["shape"] for o in st["objects"]) == ["cau", "tam_giac", "tru_vuong"], f"vat {[o['shape'] for o in st['objects']]}")
    check(all(o["mm"] for o in st["objects"]), "thieu tam theo mm")
    check(sorted(t["kind"] for t in st["trays_found"]) == ["khit", "rong"], f"khay {st['trays_found']}")
    full = {t["kind"]: t["occupied"] for t in st["trays_found"]}
    check(full == {"khit": ["luc_giac"], "rong": []}, f"o co vat {full}")
    for t, v in ((khit, "khit"), (rong, "rong")):
        got = next(q for q in st["trays_found"] if q["kind"] == v)
        for name in SLOT_X:
            near(got["slot_mm"][name], slot(t, name), 0.8, f"o {name} khay {v}")

    print("== 2. mac dinh khong quay de; hieu chinh roi quay toi vat, toi o")
    check(st["base"]["follow"] is False and st["base"]["linked"] is False, "chua bam gi ma da noi hoac quay de")

    def base(act, **kw):
        return json.loads(urllib.request.urlopen(BASE + "/api/base?" + urllib.parse.urlencode(dict(kw, act=act)), timeout=10).read())

    r = base("save")
    check(not r["ok"] and "bước 1" in r["msg"], f"chua co truc ma luu duoc: {r['msg']}")
    r = base("axis", x="nan", y=5)
    check(not r["ok"] and r["state"]["aim"]["axis"] is None, f"toa do sai: {r['msg']}")
    r = base("axis", x=AXIS_PX[0], y=AXIS_PX[1])
    check(r["ok"] and math.dist(r["state"]["aim"]["axis"], axis) < 1.0, f"truc de: {r['msg']} {r['state']['aim']['axis']}, dung {axis}")
    r = base("follow", on=1)
    check(not r["ok"] and not r["state"]["base"]["follow"], f"chua hieu chinh ma bat tu quay: {r['msg']}")
    r = base("pick")
    check(not r["ok"] and "chưa hiệu chỉnh" in r["msg"] and r["state"]["aim"]["goal"]["mm"] == r["state"]["decision"]["pick"]["mm"], r["msg"])
    spots = [None] + [(o["fx"], o["fy"]) for o in r["state"]["objects"] if o["id"] != r["state"]["decision"]["pick"]["id"]] \
        + [tuple(t["slots"][s]) for t, s in zip(r["state"]["trays_found"], ("cau", "tru_tron"))]
    for k, at in enumerate(spots):
        if at:
            r = base("go", x=at[0], y=at[1])
            check(r["ok"], f"bam vao anh de quay: {r['msg']}")
        goal = r["state"]["aim"]["goal"]
        us = r["state"]["aim"]["us"] or 1665
        r = base("nudge", us=round(real.pulse(goal["mm"])[0]) - us)
        check(r["ok"] and abs(r["state"]["aim"]["us"] - real.pulse(goal["mm"])[0]) < 1.5, f"nhich de: {r['msg']}")
        r = base("save")
        check(r["ok"] and r["state"]["aim"]["n"] == k + 1, f"luu diem: {r['msg']}")
    print(f"  day {len(spots)} diem: lech trung binh {r['state']['aim']['miss']} mm")
    r = base("nudge", us=-200)
    for act in ("pick", "place"):
        r = base(act)
        goal = r["state"]["aim"]["goal"]
        us, far = real.pulse(goal["mm"])
        off = math.radians(abs(r["state"]["aim"]["us"] - us) * 180 / 2530) * far
        check(r["ok"] and off < 1.5, f"{r['msg']}, dung la {us:.0f} us")
        print(f"  {r['msg']} (lech {off:.2f} mm)")
    r = base("follow", on=1)
    check(r["ok"] and r["state"]["base"]["follow"], f"bat tu quay: {r['msg']}")
    put(seg_mode="dark")
    check(state()["base"]["follow"] is False, "doi che do ma van de bat tu quay")
    put(seg_mode="model")
    r = {"state": wait(lambda v: v["decision"] and v["decision"]["ready"])}
    check(r["state"]["base"]["follow"] is False, "ve lai che do nay ma tu quay tu bat")
    d = r["state"]["decision"]
    near(r["state"]["aim"]["place"]["mm"], slot(khit, d["pick"]["shape"]), 0.6, "tam o de quay toi")
    r = base("dir", x=5, y=5)
    check(not r["ok"], "lenh cu theo pixel khong duoc dung o che do nay")

    print("== 3. chon tay loai khay")
    put(tray_type="rong")
    st = wait(lambda v: v["decision"] and v["decision"]["pick"] and v["decision"]["place"]["tray"] == "rong" and v["decision"]["ready"])
    check(st["decision"]["ready"] and st["decision"]["place"]["tray"] == "rong", f"{st['decision']['msg']}")
    put(tray_type="auto")

    print("== 4. trang web")
    if pathlib.Path(EDGE).exists():
        dom = subprocess.run([EDGE, "--headless=new", "--disable-gpu", "--no-first-run", f"--user-data-dir={tmp / 'prof'}",
                              "--window-size=1500,1000", "--virtual-time-budget=1500000", "--dump-dom", BASE + "/"],
                             capture_output=True, text=True, timeout=180).stdout
        m = re.search(r'<pre id="out">(.*?)</pre>', dom, re.S)
        text = html.unescape(m.group(1)) if m else "KHONG CO KET QUA\n" + dom[-600:]
        print(text.split("KET QUA")[0].rstrip())
        check("TAT CA DAT" in text, "trang web co loi")
    else:
        print("  bo qua: khong thay Microsoft Edge")
finally:
    proc.terminate()
    proc.wait(5)
err = proc.stderr.read().decode(errors="replace")
check("Traceback" not in err, "app bao loi:\n" + err[-1500:])

print()
print("KET QUA:", f"{fail} LOI" if fail else "TAT CA DAT")
sys.exit(1 if fail else 0)
