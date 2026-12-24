#pragma once
#include <Arduino.h>

const char INDEX_HTML[] PROGMEM = R"HTML(
<!DOCTYPE html><html lang="vi"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Robot Arm</title>
<style>
*{box-sizing:border-box}
body{font-family:system-ui,Segoe UI,sans-serif;margin:0;background:#121417;color:#e6e6e6;user-select:none}
header{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:2px 12px;padding:10px 16px;background:#1b1e22}
h1{font-size:18px;margin:0}
#conn{font-size:13px;padding:3px 10px;border-radius:10px;background:#a33;white-space:nowrap}
#conn.ok{background:#2a7}
#hdr{display:flex;align-items:center;gap:12px}
#wifi{font-size:13px;color:#aaa}#wifi:empty{display:none}#uWarn{color:#fc3}#uWarn:empty{display:none}
@media(max-width:600px){#hdr{display:contents}#wifi{order:3;flex-basis:100%;font-size:12px}}
#lost{background:#8a1414;color:#fff;padding:10px 16px;font-size:14px;font-weight:600}
progress{width:100%;height:18px;margin-top:10px;accent-color:#2a9d8f}
.tabs{display:flex;background:#1b1e22}
.tabs button{flex:1;padding:11px;border:0;background:none;color:#999;font-size:15px;cursor:pointer;border-bottom:3px solid transparent}
.tabs button.on{color:#fff;border-bottom-color:#2a9d8f}
main{padding:12px;max-width:1150px;margin:auto}
.bar{display:flex;flex-wrap:wrap;gap:8px;margin-bottom:8px}
.bar button{flex:1;min-width:150px;padding:12px;border:0;border-radius:8px;font-size:15px;font-weight:600;color:#fff;cursor:pointer;background:#3a3f45}
.bar button:disabled{opacity:.4;cursor:not-allowed}
#bRec{background:#b33}#bRec.on{background:#e44;animation:blink 1s infinite}
#bPlay{background:#2668a8}#bHome{background:#4a5560}#bPath{background:#2a6d55}#bPark{background:#5a4a7a}
#bStop{background:#d00;font-size:16px}#bStop.res{background:#2a9d4f}
@keyframes blink{50%{opacity:.55}}
#status{display:flex;flex-wrap:wrap;gap:6px 18px;font-size:14px;padding:8px 12px;background:#1b1e22;border-radius:8px;margin-bottom:10px}
#status .warn{color:#fc3;font-weight:600}
#status .bad{color:#f55;font-weight:700}
.grid{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:12px}
@media(max-width:860px){.grid{grid-template-columns:1fr}}
.card{background:#1b1e22;border-radius:10px;padding:10px 12px}
.card h3{margin:0 0 8px;font-size:14px;color:#aaa;font-weight:600}
canvas{width:100%;height:460px;display:block;background:radial-gradient(#1a1e23,#0b0d10);border-radius:8px;cursor:grab;touch-action:none}
.note{font-size:12px;color:#888;margin-top:6px}
.drop{border:2px dashed #555;border-radius:8px;padding:12px;margin-top:8px;font-size:13px;color:#bbb;cursor:pointer;text-align:center}
.drop.on{border-color:#4caf50;color:#fff}
#ctl.lock{opacity:.45;pointer-events:none}
.knobs,.vsl{display:flex;justify-content:space-around;flex-wrap:wrap;gap:8px}
.knob{text-align:center}
.knob svg{width:170px;height:110px;cursor:grab;touch-action:none}
.lbl{font-size:13px;color:#bbb}
.stp{display:flex;align-items:center;justify-content:center;gap:4px;margin-top:6px}
.stp button{width:36px;height:36px;border:0;border-radius:8px;background:#3a3f45;color:#fff;font-size:20px;font-weight:700;cursor:pointer;touch-action:manipulation}
.stp button:active{background:#2a9d8f}
.stp input[type=number]{width:74px;text-align:center;font-size:17px;font-weight:700;appearance:textfield;-moz-appearance:textfield}
.stp input::-webkit-inner-spin-button{-webkit-appearance:none;margin:0}
.now{font-size:13px;color:#aaa;min-height:18px;margin-top:2px;text-align:center}
.now.mv{color:#fc3}
.ctlh{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:6px 12px;margin-bottom:8px}
.ctlh h3{margin:0}
.ctlh label{font-size:13px;color:#bbb}
.vs{display:flex;flex-direction:column;align-items:center;gap:4px}
input[type=range]{accent-color:#2a9d8f;cursor:pointer}
input.v{writing-mode:vertical-lr;direction:rtl;height:170px;width:34px}
input.h{width:100%}
.keys{display:grid;grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:4px 12px;font-size:13px;color:#bbb}
kbd{display:inline-block;min-width:24px;text-align:center;padding:2px 6px;margin-right:2px;border-radius:4px;background:#2c3137;border:1px solid #444;color:#fff;font-family:inherit}
kbd.dn{background:#2a9d8f;border-color:#2a9d8f}
.row2{display:flex;flex-wrap:wrap;gap:10px;margin-bottom:10px}
.row2 #status{flex:1 1 420px;margin:0}
.spd{display:flex;align-items:center;gap:10px;padding:8px 14px;background:#1b1e22;border-radius:8px;font-size:14px}
.spd input{width:170px}
.spd b{min-width:44px;text-align:right}
.lock{opacity:.45;pointer-events:none}
.tw{overflow-x:auto}
table.cal{border-collapse:collapse;width:100%;font-size:13px}
.cal th,.cal td{padding:6px 5px;border-bottom:1px solid #2c3137;text-align:center;vertical-align:middle}
.cal th{color:#aaa;font-weight:600;font-size:12px}
.cal td:first-child{text-align:left;white-space:nowrap}
.cal small{color:#888}
.cal input.ct{width:110px}
input[type=number],select{background:#2c3137;color:#fff;border:1px solid #444;border-radius:5px;padding:5px 6px;font:inherit;font-size:13px}
input[type=number]{width:76px}
.frm{display:grid;grid-template-columns:minmax(0,1fr) auto auto;gap:8px 10px;align-items:center;font-size:13px}
.frm h4{grid-column:1/-1;margin:8px 0 0;font-size:13px;color:#aaa}
.frm .hint{grid-column:1/-1;font-size:12px;color:#888;margin-top:-4px}
.bar2{display:flex;flex-wrap:wrap;gap:8px;margin-top:12px}
.bar2 button{flex:1;min-width:120px;padding:10px;border:0;border-radius:8px;font-size:14px;font-weight:600;color:#fff;cursor:pointer;background:#3a3f45}
#bSave{background:#2a6d55}#bSave.dirty{background:#2a9d4f;box-shadow:0 0 0 2px #fc3}
ol.help{margin:8px 0 0;padding-left:20px;font-size:13px;color:#bbb;line-height:1.55}
.card h4{margin:14px 0 6px;font-size:13px;color:#aaa}
label.sw{display:inline-flex;align-items:center;gap:8px;font-size:14px;cursor:pointer}
label.sw input{width:18px;height:18px;accent-color:#2a9d8f;cursor:pointer}
#fitSt{min-height:16px}
</style></head><body>
<header><h1>Robot Arm 5DOF</h1><div id="hdr"><span id="wifi"></span><span id="conn">Mất kết nối</span></div></header>
<div id="lost" hidden>⚠ Mất kết nối với tay máy. Nếu đang phát lại, tay sẽ tự dừng sau khoảng 2 giây. Nguy hiểm thì rút nguồn servo. Đang thử kết nối lại...</div>
<div class="tabs"><button id="tabC" class="on" onclick="tab('C')">Controller</button><button id="tabH" onclick="tab('H')">Hiệu chỉnh</button><button id="tabU" onclick="tab('U')">Cập nhật</button><button id="tabV" onclick="tab('V')">Vision</button></div>
<main>
<section id="pageC">
 <div class="bar">
  <button id="bRec" onclick="send(S.rec?'rec_stop':'rec_start')">● Bắt đầu lưu</button>
  <button id="bPath" onclick="send('path_save')">💾 Lưu vào ESP32</button>
  <button id="bPlay" onclick="send(S.play?'play_stop':'play')">▶ Phát lại</button>
  <button id="bHome" onclick="send('home')">⌂ Về mặc định</button>
  <button id="bPark" onclick="send('park')">⏏ Park</button>
  <button id="bStop" onclick="send(S.estop?'resume':'estop')">⛔ DỪNG KHẨN CẤP</button>
 </div>
 <div class="row2"><div id="status"></div>
  <div class="spd">Tốc độ chung <input type="range" id="spd" min="10" max="100" step="5" value="100"><b id="spdV">100%</b></div></div>
 <div class="grid">
  <div id="slotC"><div class="card" id="model">
   <h3>Mô hình 3D</h3>
   <canvas id="cv"></canvas>
   <div class="note">Mô hình vẽ theo <b>xung lệnh</b>, tự đổi ra độ (ESP32 không đọc được góc thật của servo). Hình mờ = tư thế đích đang hướng tới.</div>
  </div></div>
  <div class="card" id="ctl">
   <div class="ctlh"><h3>Điều khiển theo xung (µs), số độ tự tính ra</h3><label>Bước mỗi lần nhấn <input type="number" id="stp" min="1" max="500" step="1"> µs</label></div>
   <div class="knobs" id="knobs"></div>
   <div class="vsl" id="vsl"></div>
   <div id="hsl" style="margin-top:10px"></div>
  </div>
 </div>
 <div class="card" style="margin-top:12px">
  <h3>Bàn phím</h3>
  <div class="keys">
   <span><kbd data-k="KeyA">A</kbd><kbd data-k="KeyD">D</kbd> xoay đế trái / phải</span>
   <span><kbd data-k="KeyW">W</kbd><kbd data-k="KeyS">S</kbd> đầu kẹp vươn ra / thu về</span>
   <span><kbd data-k="KeyQ">Q</kbd><kbd data-k="KeyE">E</kbd> đầu kẹp nâng / hạ</span>
   <span><kbd data-k="ArrowUp">↑</kbd><kbd data-k="ArrowDown">↓</kbd> gập cổ tay lên / xuống</span>
   <span><kbd data-k="ArrowLeft">←</kbd><kbd data-k="ArrowRight">→</kbd> kẹp / nhả</span>
   <span><kbd data-k="KeyR">R</kbd><kbd data-k="KeyT">T</kbd> xoay cổ tay ngược / thuận</span>
  </div>
  <div class="note">Nhấn một lần: đế, cổ tay và kẹp đi đúng số µs ở ô Bước. Giữ phím: chạy liên tục.</div>
 </div>
</section>
<section id="pageH" hidden>
 <div class="grid">
  <div id="slotH"></div>
  <div class="card" id="calG">
   <h3>Thông số chung</h3>
   <div class="frm" id="frmG"></div>
   <div class="bar2">
    <button id="bSave" onclick="send('cal_save')">💾 Lưu vào ESP32</button>
    <button onclick="send('cal_load')">↺ Đọc lại bản đã lưu</button>
    <button onclick="if(confirm('Nạp lại toàn bộ số gốc trong config.h? Chỉ giữ lại khi bấm Lưu.'))send('cal_default')">Số gốc trong code</button>
   </div>
   <div class="note" id="calSt"></div>
  </div>
 </div>
 <div class="card" style="margin-top:12px" id="calS">
  <h3>Từng servo</h3>
  <div class="tw"><table class="cal" id="calT"></table></div>
  <ol class="help">
   <li>Kéo <b>Xung thử</b> từ từ ra 2 đầu. Đặt <b>Xung min / max</b> trước chỗ khớp chạm vật hoặc servo kêu rè. Số độ dưới mỗi ô tự tính từ xung.</li>
   <li><b>Mặc định</b>: tư thế của nút "Về mặc định". <b>Park</b>: tư thế gọn để tắt nguồn. Lần bật nguồn sau, tay khởi động ở đúng tư thế park. Tự canh để cả hai không chạm mặt bàn.</li>
   <li><b>Tốc độ / Gia tốc</b> tính bằng µs mỗi giây: tay rung khi dừng thì giảm gia tốc, thấy ì thì tăng.</li>
   <li><b>Tâm 90°</b> và <b>Dải 180°</b> chỉ dùng để đổi xung ra độ (số độ trên trang, phím W/S/Q/E, mô hình 3D, chặn mặt bàn), đổi hai số này không làm servo chạy. Đưa khớp tới đúng 90° thật, gõ xung lúc đó vào <b>Tâm 90°</b>. Đưa khớp xoay thêm 90° nữa, lấy số µs vừa đi nhân 2 rồi gõ vào <b>Dải 180°</b> (tăng xung mà góc giảm thì gõ số âm).</li>
   <li>Bấm <b>Lưu vào ESP32</b>. Chưa lưu thì tắt nguồn sẽ mất.</li>
  </ol>
 </div>
 <div class="card" style="margin-top:12px" id="calB">
  <h3>Bộ bù</h3>
  <label class="sw"><input type="checkbox" id="bOn"> Bật bộ bù (tắt đi để so sánh)</label>
  <h4>Bù trọng lực: tay bị trĩu xuống vì sức nặng của chính nó</h4>
  <div class="tw"><table class="cal" id="calW"></table></div>
  <div class="bar2"><button id="bPose">Đưa tay tới tư thế đo</button><button id="bFit">Tính bù từ số đo</button></div>
  <div class="note" id="fitSt"></div>
  <h4>Bù phi tuyến và khe hở bánh răng</h4>
  <div class="tw"><table class="cal" id="calL"></table></div>
  <ol class="help">
   <li>Làm xong bảng <b>Từng servo</b> ở trên trước.</li>
   <li><b>Bù trọng lực</b>: bấm <b>Đưa tay tới tư thế đo</b> (cánh tay trên ngóc 30°, cẳng tay và bàn kẹp nằm ngang). Áp điện thoại (app đo độ nghiêng) dọc theo từng khâu, nhập góc so với phương ngang: ngóc lên là dương, chúi xuống là âm. Bấm <b>Tính bù từ số đo</b>, rồi đo lại lần nữa: lệch dưới 1° là được.</li>
   <li><b>Bù ở 45° / 135°</b>: kéo <b>Xung thử</b> tới khi hiện 45° (hoặc 135°), đo bằng thước đo góc. Khớp đi thiếu thì tăng ô bù, đi thừa thì giảm, tới khi đúng.</li>
   <li><b>Khe hở</b>: kéo Xung thử tới 90° từ phía dưới, đánh dấu chỗ dừng. Kéo lên quá 90° rồi quay về 90°, đánh dấu lần nữa. Hai chỗ dừng lệch nhau bao nhiêu độ thì nhập bấy nhiêu.</li>
   <li>Bấm <b>Lưu vào ESP32</b> để giữ.</li>
  </ol>
 </div>
</section>
<section id="pageU" hidden><div class="card">
 <h3>Nạp firmware qua WiFi (OTA)</h3>
 <div class="frm">
  <span>Firmware đang chạy</span><b id="uBuild"></b><span id="uSize" class="lbl"></span>
  <span>Chip</span><b id="uChip"></b><span></span>
  <span>Chỗ trống cho bản mới</span><b id="uFree"></b><span></span>
  <label for="uPw">Mật khẩu nạp</label><input id="uPw" type="password" inputmode="numeric" autocomplete="off"><span></span>
  <label for="uFile">File firmware (.bin)</label><input id="uFile" type="file" accept=".bin" onchange="otaShow()"><span></span>
 </div>
 <div id="uDrop" class="drop" onclick="$('uFile').click()">📋 Copy file <b>firmware_ota.bin</b> trong Finder (⌘C) rồi bấm <b>⌘V</b> trên trang này, hoặc kéo thả file vào đây, hoặc bấm vào ô này để chọn file.</div>
 <div class="note" id="uPick"></div>
 <div class="note" id="uWarn"></div>
 <div class="bar2"><button id="uGo" onclick="otaGo()">⬆ Nạp firmware</button></div>
 <progress id="uBar" max="100" value="0"></progress>
 <div class="note" id="uSt"></div>
 <ol class="help">
  <li>File nạp: bản build mới nhất để sẵn ở Desktop tên <b>firmware_ota.bin</b>; hoặc tự build bằng PlatformIO rồi lấy <b id="uPath">firmware/.pio/build/esp32s3/firmware.bin</b>. File của ESP32 thường và ESP32-S3 khác nhau, không dùng lẫn được.</li>
  <li>Laptop vào WiFi RobotArm, mở trang này. Copy file trong Finder (⌘C) rồi bấm ⌘V trên trang (hoặc kéo thả / bấm ô để chọn file).</li>
  <li>Cho tay đứng yên: không phát lại, không lưu lộ trình, không dừng khẩn cấp. Bấm <b>Nạp firmware</b>. Mật khẩu chỉ phải nhập lần đầu, trình duyệt này sẽ nhớ.</li>
  <li>Nạp xong ESP32 tự khởi động lại, WiFi RobotArm tắt vài giây. Servo giữ nguyên tư thế. Hiệu chỉnh và lộ trình đã bấm <b>Lưu vào ESP32</b> thì còn, phần chưa lưu thì mất.</li>
  <li>Trang tự kết nối lại rồi tự tải lại để dùng bản mới. Sau khoảng 15 giây vẫn chưa được thì cho laptop vào lại WiFi RobotArm. Nạp hỏng giữa chừng thì ESP32 vẫn chạy bản cũ.</li>
  <li>Nhập sai mật khẩu 5 lần thì bị khóa nạp 1 phút.</li>
 </ol>
</div></section>
<section id="pageV" hidden><div class="card"><h3>Vision</h3>Chế độ Vision chưa triển khai.</div></section>
</main>
<script>
let ws, C=null, S={u:[],ut:[],a:[],t:[],rec:0,play:0,estop:0,n:0,pi:0,spd:100};
const NAMES=['Xoay đế','Vai','Khuỷu','Gập cổ tay','Xoay cổ tay','Kẹp'];
const $=id=>document.getElementById(id);
const degOf=(i,u)=>{const c=C.servos[i];return(u-c.pmin)*180/(c.pmax-c.pmin)};
const usOf=(i,a)=>{const c=C.servos[i];return c.pmin+(c.pmax-c.pmin)*a/180};
const usClamp=(i,u)=>{const c=C.servos[i];return Math.min(c.hi,Math.max(c.lo,Math.round(u)))};
const usRate=i=>{const c=C.servos[i];return Math.abs(c.pmax-c.pmin)/180};
const fD=a=>`${+a.toFixed(1)}°`;
const usTxt=(i,u)=>`${u} µs = ${fD(degOf(i,u))}`;

function tab(t){
 stopKeys();
 for(const k of['C','H','U','V']){$('page'+k).hidden=k!=t;$('tab'+k).classList.toggle('on',k==t)}
 if(t=='C'||t=='H'){$('slot'+t).append($('model'));draw()}
}
function send(m){if(ws&&ws.readyState==1)ws.send(m)}

const lastSend=[],pend=[];
function sendUs(ch,v){
 const now=Date.now(); clearTimeout(pend[ch]);
 if(!lastSend[ch]||now-lastSend[ch]>40){lastSend[ch]=now;send('u'+ch+' '+v)}
 else pend[ch]=setTimeout(()=>{lastSend[ch]=Date.now();send('u'+ch+' '+v)},40);
}
let busy=-1;
const want=[];
function setUs(ch,u){
 if(S.ut[ch]===undefined||S.play||S.estop||S.ota){renderCh(ch);return}
 const v=usClamp(ch,u);want[ch]={v,at:Date.now()};S.ut[ch]=v;S.t[ch]=degOf(ch,v);renderCh(ch);sendUs(ch,v);
}
const stepUs=()=>Math.min(500,Math.max(1,Math.round(+$('stp').value)||C.jogUs||30));
function nudge(ch,sg){const w=want[ch];setUs(ch,(w&&Date.now()-w.at<600?w.v:S.ut[ch])+sg*stepUs())}
const valBox=ch=>`<div class="stp"><button onclick="nudge(${ch},-1)">−</button><input type="number" id="n${ch}" step="1"><button onclick="nudge(${ch},1)">+</button></div><div class="now" id="v${ch}"></div>`;
function bindBox(d,ch){
 const n=d.querySelector('input[type=number]');
 onCommit(n,()=>{const v=Math.round(+n.value);if(v>0)setUs(ch,v);else renderCh(ch)});
 n.onkeydown=e=>{if(e.key=='Enter')n.blur()};
}

function knob(ch){
 const c=C.servos[ch], d=document.createElement('div'); d.className='knob';
 d.innerHTML=`<div class="lbl">${NAMES[ch]} · CH${c.ch}</div>
 <svg viewBox="0 0 170 110"><path d="M15 95 A70 70 0 0 1 155 95" fill="none" stroke="#2c3137" stroke-width="14" stroke-linecap="round"/>
 <path id="ka${ch}" fill="none" stroke="#2a9d8f" stroke-width="14" stroke-linecap="round"/>
 <line id="kt${ch}" x1="85" y1="95" stroke="#fc3" stroke-width="2" stroke-dasharray="4 3"/>
 <circle cx="85" cy="95" r="6" fill="#555"/><circle id="kh${ch}" r="11" fill="#fff"/></svg>`+valBox(ch);
 bindBox(d,ch);
 const svg=d.querySelector('svg');
 const pick=e=>{const r=svg.getBoundingClientRect();
  const x=(e.clientX-r.left)*170/r.width-85, y=95-(e.clientY-r.top)*110/r.height;
  let a=Math.atan2(y,x)*180/Math.PI; if(a<0)a=x>0?0:180;
  const cc=C.servos[ch]; setUs(ch,cc.hi-(cc.hi-cc.lo)*a/180)};
 svg.onpointerdown=e=>{busy=ch;svg.setPointerCapture(e.pointerId);pick(e)};
 svg.onpointermove=e=>{if(busy==ch)pick(e)};
 svg.onpointerup=svg.onpointercancel=()=>{busy=-1};
 return d;
}
function knobPos(ch,u){const c=C.servos[ch],r=Math.PI*Math.min(1,Math.max(0,(c.hi-u)/(c.hi-c.lo)));return[85+70*Math.cos(r),95-70*Math.sin(r)]}
function drawKnob(ch,cur,tgt){
 const [x,y]=knobPos(ch,cur),[tx,ty]=knobPos(ch,tgt);
 $('kh'+ch).setAttribute('cx',x);$('kh'+ch).setAttribute('cy',y);
 $('ka'+ch).setAttribute('d',`M15 95 A70 70 0 0 1 ${x} ${y}`);
 $('kt'+ch).setAttribute('x2',tx);$('kt'+ch).setAttribute('y2',ty);
}

function slider(ch,cls){
 const c=C.servos[ch], d=document.createElement('div'); d.className=cls=='v'?'vs':'';
 d.innerHTML=`<div class="lbl">${NAMES[ch]} · CH${c.ch}</div>
 <input type="range" class="${cls}" id="r${ch}" min="${c.lo}" max="${c.hi}" value="${c.hu}">`+valBox(ch);
 bindBox(d,ch);
 const r=d.querySelector('input[type=range]');
 r.onpointerdown=()=>busy=ch; r.onpointerup=r.onblur=()=>busy=-1;
 r.oninput=()=>setUs(ch,+r.value);
 r.onkeydown=e=>e.preventDefault();
 return d;
}

function build(){
 $('knobs').append(knob(0),knob(4));
 $('vsl').append(slider(1,'v'),slider(2,'v'),slider(3,'v'));
 $('hsl').append(slider(5,'h'));
 $('spd').min=C.spdMin||10;
 let st=0;try{st=+localStorage.getItem('robotarm_step')}catch(e){}
 const q=$('stp');q.value=st>=1&&st<=500?st:C.jogUs||30;
 q.onchange=()=>{q.value=stepUs();try{localStorage.setItem('robotarm_step',q.value)}catch(e){}};
 q.onkeydown=e=>{if(e.key=='Enter')q.blur()};
 buildCal(); otaInfo();
 try{const m=sessionStorage.getItem('robotarm_new');if(m){sessionStorage.removeItem('robotarm_new');tab('U');$('uSt').textContent=m}}catch(e){}
}
function applyCfg(){
 for(const ch of[1,2,3,5]){const r=$('r'+ch),c=C.servos[ch];r.min=c.lo;r.max=c.hi}
 S.a=S.u.map((v,i)=>degOf(i,v)); S.t=S.ut.map((v,i)=>degOf(i,v));
 fillCal(); otaInfo(); render();
}

const SEG=[['Vai','cánh tay trên'],['Khuỷu','cẳng tay'],['Gập cổ tay','bàn kẹp']];
function incl(cf,a){const J=k=>cf.dir[k]*(a[k+1]-cf.zero[k]);const A1=J(0),A2=A1+J(1);return[A1,A2,A2+J(2)]}
function gravN(cf,a){const D=Math.PI/180,[A1,A2,A3]=incl(cf,a).map(v=>v*D),[mu,me,mf,mw,mh]=cf.comp.m,hc=cf.comp.hc,L1=cf.L[1],L2=cf.L[2];
 const mom=(c1,c2,c3)=>{const m2=mh*hc*c3,m1=(mf/2+mw+mh)*L2*c2+m2;return[(mu/2+me+mf+mw+mh)*L1*c1+m1,m1,m2]};
 const m=mom(Math.cos(A1),Math.cos(A2),Math.cos(A3)),r=mom(1,1,1);return m.map((v,k)=>r[k]>0?v/r[k]:0)}
function linAt(cp,i,a){const lo=a<90,d=Math.abs(a-(lo?45:135));return cp.lin[i][lo?0:1]*Math.max(0,1-d/45)}
const fmtCo=v=>v===undefined?'':(v>0?'+':'')+(+v).toFixed(1)+'°';
const KIN=[['Vai','cánh tay trên nằm ngang'],['Khuỷu','cẳng tay thẳng hàng cánh tay trên'],['Gập cổ tay','bàn kẹp thẳng hàng cẳng tay']];
function onCommit(el,fn){el.oninput=()=>el.dataset.e=1;el.onchange=()=>{delete el.dataset.e;fn()};el.onblur=()=>{if(el.dataset.e){delete el.dataset.e;fn()}}}
const usSign=i=>C.servos[i].pmax>C.servos[i].pmin?1:-1;
function buildCal(){
 $('frmG').innerHTML=`<h4>Tần số PWM</h4><label for="gF">Tần số đo được (Hz)</label><input id="gF" type="number" step="0.01"><span id="gO" class="lbl"></span>
  <div class="hint">Đo bằng đồng hồ có thang Hz ở chân PWM bất kỳ của PCA9685. Không có đồng hồ thì để nguyên: số xung chỉnh trên trang này vẫn dùng đúng.</div>
  <h4>Động học: để IK và mô hình 3D khớp tay thật</h4>`+
  KIN.map((k,i)=>`<label for="gz${i}">${k[0]}: xung khi ${k[1]} (µs) <small id="gk${i}" class="lbl"></small></label><input id="gz${i}" type="number" step="1"><select id="gd${i}"><option value="1">chiều +1</option><option value="-1">chiều −1</option></select>`).join('')+
  `<div class="hint">Chiều +1: tăng xung thì khâu ngóc lên. Kiểm tra bằng cách so mô hình 3D với tay thật ở vài tư thế.</div>
  <h4>Chặn mặt bàn</h4><label for="gG">Áp dụng cho mọi lệnh</label><select id="gG"><option value="0">0 · Không chặn, tự canh</option><option value="1">1 · Chặn</option></select><span></span>
  <label for="gZ">Đầu kẹp thấp nhất (mm trên mặt bàn)</label><input id="gZ" type="number" step="1"><span></span>
  <div class="hint">Không chặn: mọi lệnh, kể cả chương trình tự chạy, đều xuống được hết xung min/max, tự canh để đầu kẹp không chạm bàn. Số mm chỉ dùng khi chọn 1.</div>
  <h4>Chống rung đế</h4><label for="gC">Lực giữ của servo đế</label><select id="gC"><option value="0">0 · Luôn giữ</option><option value="1">1 · Đứng yên thì nhả</option><option value="2">2 · Như 1, đang xoay thì giữ nhẹ</option></select><span></span>
  <div class="hint">Đế đứng yên ở giữa mà rung: chọn 1. Đang xoay vẫn rung: thử 2, nếu xoay giật hơn thì về 1. Gần xung min/max đế luôn được giữ.</div>`;
 onCommit($('gF'),()=>{const f=+$('gF').value;if(f>0)send('calg osc '+Math.round(f*4096*(C.pre+1)))});
 KIN.forEach((k,i)=>{const f=()=>send(`calg kin ${i} ${+degOf(i+1,+$('gz'+i).value).toFixed(3)} ${$('gd'+i).value*usSign(i+1)}`);onCommit($('gz'+i),f);$('gd'+i).onchange=f});
 onCommit($('gZ'),()=>send('calg floor '+Math.round(+$('gZ').value)));
 $('gC').onchange=()=>send('calg calm '+$('gC').value);
 $('gG').onchange=()=>send('calg guard '+$('gG').value);
 const cell=(id,i,st)=>`<td><input type="number" id="${id}${i}" step="${st}"><div><small id="${id}d${i}"></small></div></td>`;
 $('calT').innerHTML='<tr><th>Khớp</th><th>Xung thử</th><th>Xung min<br>(µs)</th><th>Xung max<br>(µs)</th><th>Mặc định<br>(µs)</th><th>Park<br>(µs)</th><th>Tốc độ<br>(µs/s)</th><th>Gia tốc<br>(µs/s²)</th><th>Tâm 90°<br>(µs)</th><th>Dải 180°<br>(µs)</th></tr>'+
  C.servos.map((c,i)=>`<tr><td>${NAMES[i]}<br><small>CH${c.ch}</small></td>
   <td><input type="range" class="ct" id="ct${i}"><div class="lbl" id="cv${i}"></div></td>
   ${cell('cn',i,1)}${cell('cx',i,1)}${cell('ch',i,1)}${cell('cq',i,1)}${cell('cs',i,50)}${cell('ca',i,500)}
   <td><input type="number" id="cc${i}" step="5"></td>
   <td><input type="number" id="cr${i}" step="10"><div><small id="cp${i}"></small></div></td></tr>`).join('');
 C.servos.forEach((c,i)=>{
  const r=$('ct'+i); r.onpointerdown=()=>busy=i; r.onpointerup=r.onblur=()=>busy=-1;
  r.oninput=()=>setUs(i,+r.value); r.onkeydown=e=>e.preventDefault();
  const pul=()=>{const m=+$('cc'+i).value,w=+$('cr'+i).value;send(`calu ${i} pul ${Math.round(m-w/2)} ${Math.round(m+w/2)}`)};
  onCommit($('cc'+i),pul); onCommit($('cr'+i),pul);
  const lim=()=>send(`calu ${i} lim ${Math.round(+$('cn'+i).value)} ${Math.round(+$('cx'+i).value)}`);
  onCommit($('cn'+i),lim); onCommit($('cx'+i),lim);
  onCommit($('ch'+i),()=>send(`calu ${i} home ${Math.round(+$('ch'+i).value)}`));
  onCommit($('cq'+i),()=>send(`calu ${i} park ${Math.round(+$('cq'+i).value)}`));
  onCommit($('cs'+i),()=>send(`calu ${i} vel ${Math.round(+$('cs'+i).value)}`));
  onCommit($('ca'+i),()=>send(`calu ${i} acc ${Math.round(+$('ca'+i).value)}`));
 });
 buildComp();
 fillCal();
}
function buildComp(){
 $('calW').innerHTML='<tr><th>Khớp</th><th>Khâu nghiêng<br>theo lệnh</th><th>Khâu nghiêng<br>đo được (°)</th><th>Võng khi<br>vươn ngang (°)</th><th>Đang bù</th></tr>'+
  SEG.map((g,k)=>`<tr><td>${g[0]}<br><small>${g[1]}</small></td><td id="wa${k}"></td><td><input type="number" id="wm${k}" step="0.1"></td><td><input type="number" id="ws${k}" step="0.1"></td><td id="wo${k}"></td></tr>`).join('');
 $('calL').innerHTML='<tr><th>Khớp</th><th>Bù ở 45°<br>(°)</th><th>Bù ở 135°<br>(°)</th><th>Khe hở<br>(°)</th><th>Đang bù</th></tr>'+
  C.servos.map((c,i)=>`<tr><td>${NAMES[i]}<br><small>CH${c.ch}</small></td><td><input type="number" id="la${i}" step="0.5"></td><td><input type="number" id="lb${i}" step="0.5"></td><td><input type="number" id="lg${i}" step="0.5" min="0"></td><td id="lo${i}"></td></tr>`).join('');
 $('bOn').onchange=()=>send('calg comp '+($('bOn').checked?1:0));
 SEG.forEach((g,k)=>onCommit($('ws'+k),()=>send(`calg sag ${k} ${(+$('ws'+k).value).toFixed(2)}`)));
 C.servos.forEach((c,i)=>{const f=()=>send(`cal ${i} lin ${(+$('la'+i).value).toFixed(2)} ${(+$('lb'+i).value).toFixed(2)}`);
  onCommit($('la'+i),f);onCommit($('lb'+i),f);onCommit($('lg'+i),()=>send(`cal ${i} gap ${(+$('lg'+i).value).toFixed(2)}`))});
 $('bPose').onclick=measurePose; $('bFit').onclick=fitSag;
}
function measurePose(){
 const u=[30,-30,0].map((w,k)=>usClamp(k+1,usOf(k+1,C.zero[k]+w/C.dir[k])));
 for(const k of[1,2,0,1,2])send(`u${k+1} ${u[k]}`);
 $('fitSt').textContent=`Đang đưa tới vai ${usTxt(1,u[0])}, khuỷu ${usTxt(2,u[1])}, gập cổ tay ${usTxt(3,u[2])}. Chờ tay dừng hẳn rồi đo.`;
}
function fitSag(){
 const st=$('fitSt'),cp=C.comp;
 if(S.u.length<6||S.u.some((v,i)=>v!=S.ut[i])){st.textContent='Tay đang chạy: chờ dừng hẳn rồi bấm lại.';return}
 const m=[0,1,2].map(k=>$('wm'+k).value===''?NaN:+$('wm'+k).value);
 if(m.some(v=>!isFinite(v)||Math.abs(v)>90)){st.textContent='Nhập đủ 3 góc đo được (từ −90° đến 90°).';return}
 const A=incl(C,S.a),g=gravN(C,S.a),e=m.map((v,k)=>v-A[k]),ej=[e[0],e[1]-e[0],e[2]-e[1]];
 if(g.some(v=>Math.abs(v)<0.3)){st.textContent='Ở tư thế này tay gần thẳng đứng nên đo không chính xác. Bấm "Đưa tay tới tư thế đo" trước.';return}
 const nw=ej.map((v,k)=>(cp.on?cp.sag[k]:0)-v/g[k]);
 if(nw.some(v=>Math.abs(v)>25)){st.textContent='Kết quả quá lớn (trên 25°): kiểm tra lại cách đo và dấu +/−.';return}
 nw.forEach((v,k)=>send(`calg sag ${k} ${v.toFixed(2)}`)); if(!cp.on)send('calg comp 1');
 for(let k=0;k<3;k++)$('wm'+k).value='';
 st.textContent=`Đã tính võng khi vươn ngang: vai ${nw[0].toFixed(1)}°, khuỷu ${nw[1].toFixed(1)}°, gập cổ tay ${nw[2].toFixed(1)}°. Đo lại lần nữa để kiểm tra.`;
}
function fillCal(){
 const set=(id,v)=>{const e=$(id);if(e&&!e.dataset.e)e.value=v};
 C.servos.forEach((c,i)=>{
  const r=$('ct'+i); r.min=c.lo; r.max=c.hi;
  set('cc'+i,(c.pmin+c.pmax)/2); set('cr'+i,c.pmax-c.pmin); $('cp'+i).textContent=`0°=${c.pmin} · 180°=${c.pmax}`;
  for(const [id,v] of[['cn',c.lo],['cx',c.hi],['ch',c.hu],['cq',c.pu]]){set(id+i,v);$(id+'d'+i).textContent=fD(degOf(i,v))}
  for(const [id,v,un] of[['cs',c.vu,'°/s'],['ca',c.au,'°/s²']]){set(id+i,v);$(id+'d'+i).textContent=Math.round(v/usRate(i))+un}
  set('la'+i,+C.comp.lin[i][0]); set('lb'+i,+C.comp.lin[i][1]); set('lg'+i,+C.comp.gap[i]);
 });
 $('bOn').checked=!!C.comp.on; for(let k=0;k<3;k++)set('ws'+k,+C.comp.sag[k]);
 set('gF',(C.osc/4096/(C.pre+1)).toFixed(2)); $('gO').textContent=`thạch anh ${Math.round(C.osc).toLocaleString('vi-VN')} Hz`;
 for(let k=0;k<3;k++){set('gz'+k,Math.round(usOf(k+1,C.zero[k])));set('gd'+k,C.dir[k]*usSign(k+1)<0?'-1':'1');$('gk'+k).textContent='= '+fD(+C.zero[k])}
 set('gZ',+C.floor); set('gC',C.calm); set('gG',C.guard);
}
function renderCh(i){
 const u=S.u[i],t=S.ut[i]; if(u===undefined)return;
 const v=$('v'+i),n=$('n'+i); v.textContent=usTxt(i,u); v.classList.toggle('mv',u!=t); if(!n.dataset.e)n.value=t;
 if(i==0||i==4)drawKnob(i,u,t); else if(busy!=i)$('r'+i).value=t;
 const ct=$('ct'+i); if(ct){if(busy!=i)ct.value=t;$('cv'+i).textContent=usTxt(i,u)+(u!=t?` → ${t} µs`:'');ct.disabled=!!(S.play||S.estop)}
}
function render(){
 for(let i=0;i<6;i++)renderCh(i);
 const R=$('bRec'),P=$('bPlay'),X=$('bStop');
 R.classList.toggle('on',!!S.rec); R.textContent=S.rec?'■ Dừng lưu':'● Bắt đầu lưu';
 P.textContent=S.play?'■ Dừng phát':'▶ Phát lại';
 X.classList.toggle('res',!!S.estop); X.textContent=S.estop?'▶ Tiếp tục':'⛔ DỪNG KHẨN CẤP';
 R.disabled=!!(S.play||S.estop||S.ota); P.disabled=!!(S.rec||S.estop||S.ota||(!S.play&&!S.n)); $('bHome').disabled=!!(S.estop||S.ota);
 const B=$('bPath'),K=$('bPark');
 B.disabled=!!(S.rec||S.play||S.estop||S.ota||!S.n||S.ps); B.textContent=S.ps?'✓ Đã lưu vào ESP32':'💾 Lưu vào ESP32';
 K.disabled=!!(S.estop||S.ota); K.textContent=S.park?'⏏ Đang về park...':'⏏ Park';
 $('ctl').classList.toggle('lock',!!(S.play||S.estop||S.ota));
 $('calG').classList.toggle('lock',!!S.play); $('calS').classList.toggle('lock',!!S.play); $('calB').classList.toggle('lock',!!S.play);
 if(S.a.length==6&&S.co){const A=incl(C,S.a);for(let k=0;k<3;k++){$('wa'+k).textContent=A[k].toFixed(1)+'°';$('wo'+k).textContent=fmtCo(S.co[k+1])}
  for(let i=0;i<6;i++)$('lo'+i).textContent=fmtCo(S.co[i])}
 $('bSave').classList.toggle('dirty',!!S.cd);
 {const w=[];if(S.n&&!S.ps&&!S.rec)w.push(`lộ trình ${S.n} điểm chưa lưu vào ESP32`);if(S.cd)w.push('hiệu chỉnh chưa lưu');
  $('uWarn').textContent=w.length?`⚠ Nạp xong ESP32 khởi động lại: ${w.join(' và ')} sẽ mất. Lưu trước rồi hãy nạp.`:''}
 $('calSt').innerHTML=S.play?'Đang phát lại: dừng phát trước khi hiệu chỉnh.':S.cd?'<span style="color:#fc3">● Có thay đổi chưa lưu. Bấm "Lưu vào ESP32" để giữ sau khi tắt nguồn.</span>':'Không có thay đổi chưa lưu.';
 if(!spdBusy&&Date.now()>=spdUntil&&S.spd){$('spd').value=S.spd;$('spdV').textContent=S.spd+'%'}
 let st=[];
 if(S.pca===0)st.push('<span class="bad">⚠ Không thấy PCA9685 - kiểm tra dây SDA('+C.i2c[0]+')/SCL('+C.i2c[1]+'), VCC 3.3V, GND</span>');
 if(S.ota)st.push('<span class="bad">ĐANG NẠP FIRMWARE - đừng tắt nguồn</span>');
 if(S.estop)st.push('<span class="bad">DỪNG KHẨN CẤP - servo thả lỏng</span>');
 if(S.rec)st.push('<span class="warn">● ĐANG LƯU</span>');
 if(S.play)st.push(`<span class="warn">▶ ĐANG PHÁT ${S.pi}/${S.n}</span>`);
 st.push(`<span>Lộ trình: <b>${S.n}</b> điểm${S.n&&!S.rec?(S.ps?' (đã lưu vào ESP32)':' (chưa lưu vào ESP32, tắt nguồn sẽ mất)'):''}</span>`);
 if(S.cd)st.push('<span class="warn">Hiệu chỉnh chưa lưu</span>');
 if(S.be===0&&!S.estop)st.push('<span>Đế đang nhả lực (chống rung)</span>');
 st.push(`<span>Đầu kẹp: r=${S.r} mm, z=${S.z} mm</span>`);
 if(lastMsg)st.push(`<span class="warn">${lastMsg}</span>`);
 $('status').innerHTML=st.join('');
 draw();
}
const fmtKB=b=>Math.round(b/1024).toLocaleString('vi-VN')+' KB';
const chipName=c=>({0:'ESP32 thường',9:'ESP32-S3'})[c]||'chip '+c;
function otaInfo(){$('uBuild').textContent=C.build||'?';$('uChip').textContent=C.chip!=null?chipName(C.chip):'?';
 $('uPath').textContent='firmware/.pio/build/'+(C.chip===0?'esp32doit-devkit-v1':'esp32s3')+'/firmware.bin';$('uSize').textContent=C.fw?fmtKB(C.fw):'';$('uFree').textContent=C.otaMax?fmtKB(C.otaMax):'?';
 if(!$('uPw').value){try{const p=localStorage.getItem('robotarm_otaPw');if(p)$('uPw').value=p}catch(e){}}}
function otaShow(msg){const f=$('uFile').files[0];
 $('uPick').textContent=(msg?msg+' ':'')+(f?`Đã có file: ${f.name}, ${fmtKB(f.size)}${f.lastModified?', sửa lúc '+new Date(f.lastModified).toLocaleString('vi-VN'):''}. Bấm Nạp firmware.`:'')}
const binOf=l=>[...(l||[])].find(f=>/\.bin$/i.test(f.name))||null;
function otaTake(list,e){
 const all=[...(list||[])];if(!all.length)return;
 e.preventDefault();tab('U');const f=binOf(all);
 if(!f){otaShow('Chỉ nhận file .bin (firmware_ota.bin).');return}
 const d=new DataTransfer();d.items.add(f);$('uFile').files=d.files;$('uSt').textContent='';otaShow()}
document.addEventListener('paste',e=>otaTake(e.clipboardData&&e.clipboardData.files,e));
document.addEventListener('dragover',e=>{if(e.dataTransfer&&[...e.dataTransfer.types].includes('Files')){e.preventDefault();$('uDrop').classList.add('on')}});
document.addEventListener('dragleave',()=>$('uDrop').classList.remove('on'));
document.addEventListener('drop',e=>{$('uDrop').classList.remove('on');otaTake(e.dataTransfer&&e.dataTransfer.files,e)});
function otaText(code,body){
 if(code==403)return `Sai mật khẩu nạp (còn ${body} lần thử).`;
 if(code==423)return `Nhập sai ${C.otaTries||5} lần: khóa nạp, thử lại sau ${body} giây.`;
 if(code==409)return body=='estop'?'Đang dừng khẩn cấp: bấm Tiếp tục trước khi nạp.':body=='busy'?'Đang có một lần nạp khác.':'Tay đang chạy, đang phát lại hoặc đang lưu lộ trình: dừng hẳn rồi nạp.';
 const t={bad:'File không phải firmware ESP32.',begin:'Không mở được vùng nhớ nạp.',write:'Lỗi ghi flash. ESP32 vẫn chạy bản cũ.',end:'File hỏng hoặc thiếu. ESP32 vẫn chạy bản cũ.',chip:'File build cho loại chip khác (ESP32 thường và ESP32-S3 dùng file khác nhau). ESP32 vẫn chạy bản cũ.',nofile:'ESP32 không nhận được file.'};
 return t[body]||`Lỗi ${code}: ${body}`;
}
async function otaGo(){
 const st=$('uSt'),f=$('uFile').files[0],pw=$('uPw').value.trim();
 if(SIM_CFG){st.textContent='Đây là bản mô phỏng: chỉ nạp được khi mở trang từ ESP32 thật (http://192.168.4.1).';return}
 if(!f){st.textContent='Chọn file firmware.bin trước.';return}
 if(!pw){st.textContent='Nhập mật khẩu nạp.';return}
 if(C.otaMax&&f.size>C.otaMax){st.textContent=`File ${fmtKB(f.size)} lớn hơn chỗ trống ${fmtKB(C.otaMax)}.`;return}
 const h=new Uint8Array(await f.slice(0,16).arrayBuffer());
 if(h[0]!=0xE9){st.textContent=otaText(400,'bad')+' Chọn đúng file firmware.bin trong thư mục .pio/build.';return}
 const fc=h.length>=14?h[12]|h[13]<<8:null;
 if(C.chip!=null&&fc!=null&&fc!=C.chip){st.textContent=`File này build cho ${chipName(fc)}, board đang chạy là ${chipName(C.chip)}. Chọn đúng file của ${chipName(C.chip)}.`;return}
 let r;try{r=await fetch('/ota?pw='+encodeURIComponent(pw))}catch(e){st.textContent='Không gửi được tới ESP32: kiểm tra WiFi.';return}
 if(r.status==403||r.status==423){try{localStorage.removeItem('robotarm_otaPw')}catch(e){}}
 if(r.status!=200){st.textContent=otaText(r.status,await r.text());return}
 try{localStorage.setItem('robotarm_otaPw',pw)}catch(e){}
 const x=new XMLHttpRequest(),b=$('uGo'); b.disabled=true; $('uBar').value=0;
 x.open('POST','/update?pw='+encodeURIComponent(pw));
 x.upload.onprogress=e=>{if(e.lengthComputable){const k=Math.round(e.loaded*100/e.total);$('uBar').value=k;st.textContent=`Đang gửi file ${k}%. Đừng tắt nguồn, đừng đóng trang.`}};
 x.upload.onload=()=>{$('uBar').value=100;st.textContent='Đã gửi hết file. ESP32 đang ghi nốt và kiểm tra, đừng tắt nguồn...'};
 x.onload=()=>{b.disabled=false;if(x.status==200){$('uBar').value=100;otaWait=C.build;st.textContent='Nạp xong. ESP32 đang khởi động lại, trang sẽ tự kết nối lại...'}else st.textContent=otaText(x.status,x.responseText)};
 x.onerror=()=>{b.disabled=false;st.textContent='Mất kết nối trong lúc nạp. ESP32 vẫn chạy bản cũ, thử lại.'};
 const fd=new FormData(); fd.append('firmware',f,f.name); st.textContent='Đang gửi file 0%. Đừng tắt nguồn, đừng đóng trang.'; x.send(fd);
}
let lastMsg='',msgTimer;
function showMsg(m){if(!m)return;lastMsg=m;clearTimeout(msgTimer);msgTimer=setTimeout(()=>{lastMsg='';render()},3000)}

const V={add:(a,b)=>[a[0]+b[0],a[1]+b[1],a[2]+b[2]],sub:(a,b)=>[a[0]-b[0],a[1]-b[1],a[2]-b[2]],
 mul:(a,k)=>[a[0]*k,a[1]*k,a[2]*k],dot:(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2],
 cross:(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]],
 norm:a=>{const l=Math.hypot(a[0],a[1],a[2])||1;return[a[0]/l,a[1]/l,a[2]/l]}};
const CAM0={yaw:0.75,pitch:0.42,dist:950}, cam={...CAM0}, LOOK=[0,0,170];
const LIGHT=V.norm([0.5,-0.3,1]);

function fk(a){
 const [L0,L1,L2,L3]=C.L, rad=Math.PI/180;
 const t1=C.dir[0]*(a[1]-C.zero[0])*rad, t2=C.dir[1]*(a[2]-C.zero[1])*rad, t3=C.dir[2]*(a[3]-C.zero[2])*rad;
 const p=[[0,0],[0,L0]];
 p.push([p[1][0]+L1*Math.cos(t1),p[1][1]+L1*Math.sin(t1)]);
 p.push([p[2][0]+L2*Math.cos(t1+t2),p[2][1]+L2*Math.sin(t1+t2)]);
 p.push([p[3][0]+L3*Math.cos(t1+t2+t3),p[3][1]+L3*Math.sin(t1+t2+t3)]);
 return {p,phi:t1+t2+t3};
}

function scene(a){
 const F=[], {p}=fk(a), b=(a[0]-90)*Math.PI/180;
 const f=[-Math.sin(b),Math.cos(b),0], s=[Math.cos(b),Math.sin(b),0];
 const P=q=>[f[0]*q[0],f[1]*q[0],q[1]], pt=p.map(P);
 const face=(pts,col)=>F.push({pts,col});
 const box=(p0,p1,side,w,h,col)=>{
  const u=V.norm(V.sub(p1,p0)), v=V.norm(V.cross(u,side)), sd=V.cross(v,u);
  const c=(o,i,j)=>V.add(o,V.add(V.mul(sd,i*w/2),V.mul(v,j*h/2)));
  const A=[c(p0,-1,-1),c(p0,1,-1),c(p0,1,1),c(p0,-1,1)], B=[c(p1,-1,-1),c(p1,1,-1),c(p1,1,1),c(p1,-1,1)];
  face(A,col);face(B,col);for(let i=0;i<4;i++){const k=(i+1)%4;face([A[i],A[k],B[k],B[i]],col)}};
 const cyl=(r,z0,z1,col,rot=0,n=24)=>{
  const ring=z=>Array.from({length:n},(_,i)=>{const t=rot+i*2*Math.PI/n;return[r*Math.cos(t),r*Math.sin(t),z]});
  const A=ring(z0),B=ring(z1); face(A,col);face(B,col);
  for(let i=0;i<n;i++){const k=(i+1)%n;face([A[i],A[k],B[k],B[i]],col)}};

 cyl(37.5,0,37,'#2e3d47'); cyl(37.5,37,42,'#4ca8a6',b);
 box([0,0,42],V.add(pt[1],[0,0,16]),f,58,40,'#297d85');
 box(V.add(V.mul(f,30),[0,0,42.5]),V.add(V.mul(f,37),[0,0,42.5]),s,8,1,'#e56e33');

 box(pt[1],pt[2],s,50,22,'#4ca8a6');
 box(pt[2],pt[3],s,44,20,'#297d85');
 for(const k of[1,2,3])box(V.add(pt[k],V.mul(s,-31)),V.add(pt[k],V.mul(s,31)),f,k==3?18:24,k==3?18:24,'#333640');

 const hd=V.norm(V.sub(pt[4],pt[3])), L3=C.L[3], tip=C.tip||L3+23, rho=(a[4]-90)*Math.PI/180;
 const s2=V.add(V.mul(s,Math.cos(rho)),V.mul(V.cross(hd,s),Math.sin(rho)));
 const c5=C.servos[5], gap=6+44*(a[5]-c5.min)/(c5.max-c5.min);
 box(pt[3],V.add(pt[3],V.mul(hd,L3-22)),s2,gap+30,16,'#e56e33');
 for(const sg of[-1,1]){const o=V.mul(s2,sg*(gap/2+6));
  box(V.add(V.add(pt[3],V.mul(hd,L3-22)),o),V.add(V.add(pt[3],V.mul(hd,tip)),o),s2,12,14,'#d9d9d9')}
 return F;
}
function hexRgb(h){const n=parseInt(h.slice(1),16);return[n>>16,(n>>8)&255,n&255]}

let drawReq=0, disp=null;
function draw(){if(!drawReq)drawReq=requestAnimationFrame(frame)}
function frame(){
 drawReq=0; if(!C||S.a.length<6)return;
 if(!disp)disp=[...S.a];
 let moving=false;
 for(let i=0;i<6;i++){const d=S.a[i]-disp[i];if(Math.abs(d)>0.05){disp[i]+=d*0.4;moving=true}else disp[i]=S.a[i]}
 draw3d(); if(moving)draw();
}
function draw3d(){
 if(!C||S.a.length<6)return;
 const cv=$('cv'), dpr=devicePixelRatio||1, rc=cv.getBoundingClientRect(), W=rc.width, H=rc.height;
 if(cv.width!=Math.round(W*dpr)||cv.height!=Math.round(H*dpr)){cv.width=Math.round(W*dpr);cv.height=Math.round(H*dpr)}
 const g=cv.getContext('2d'); g.setTransform(dpr,0,0,dpr,0,0); g.clearRect(0,0,W,H);

 const cp=Math.cos(cam.pitch), e=[cp*Math.sin(cam.yaw),cp*Math.cos(cam.yaw),Math.sin(cam.pitch)];
 const eye=V.add(LOOK,V.mul(e,cam.dist)), fw=V.mul(e,-1), rt=V.norm(V.cross(fw,[0,0,1])), up=V.cross(rt,fw), fl=H*1.5;
 const pr=q=>{const d=V.sub(q,eye),z=V.dot(d,fw);return[W/2+V.dot(d,rt)*fl/z,H/2-V.dot(d,up)*fl/z,z]};

 g.lineWidth=1;
 for(let i=-400;i<=400;i+=50){g.strokeStyle=i?'#23272c':'#3a4048';
  for(const [A,B] of[[[i,-400,0],[i,400,0]],[[-400,i,0],[400,i,0]]]){const a=pr(A),b=pr(B);
   if(a[2]>1&&b[2]>1){g.beginPath();g.moveTo(a[0],a[1]);g.lineTo(b[0],b[1]);g.stroke()}}}
 const fa=pr([0,430,0]); g.fillStyle='#777'; g.font='12px system-ui'; if(fa[2]>1)g.fillText('trước',fa[0]-14,fa[1]);
 const paint=(F,alpha)=>{
  const L=[];
  for(const fc of F){const q=fc.pts.map(pr); if(q.some(v=>v[2]<5))continue;
   const n=V.norm(V.cross(V.sub(fc.pts[1],fc.pts[0]),V.sub(fc.pts[2],fc.pts[0])));
   L.push({q,col:fc.col,z:q.reduce((t,v)=>t+v[2],0)/q.length,l:0.45+0.55*Math.abs(V.dot(n,LIGHT))})}
  L.sort((x,y)=>y.z-x.z); g.globalAlpha=alpha;
  for(const o of L){const [r,gg,bb]=hexRgb(o.col).map(c=>Math.round(c*o.l));
   g.fillStyle=`rgb(${r},${gg},${bb})`; g.strokeStyle=`rgba(0,0,0,${alpha<1?0:0.35})`;
   g.beginPath(); o.q.forEach((v,i)=>i?g.lineTo(v[0],v[1]):g.moveTo(v[0],v[1])); g.closePath(); g.fill(); g.stroke()}
  g.globalAlpha=1};
 paint(scene(disp),1);
 if(S.a.some((v,i)=>v!=S.t[i]))paint(scene(S.t),0.22);
 g.fillStyle='#888'; g.font='12px system-ui';
 g.fillText('Kéo chuột: xoay · Lăn chuột: phóng to/nhỏ · Nhấp đúp: góc nhìn mặc định',10,H-10);
}

(()=>{const cv=$('cv');let drag=null;
 cv.onpointerdown=e=>{drag=[e.clientX,e.clientY];cv.setPointerCapture(e.pointerId);cv.style.cursor='grabbing'};
 cv.onpointermove=e=>{if(!drag)return;cam.yaw-=(e.clientX-drag[0])*0.01;
  cam.pitch=Math.min(1.5,Math.max(0.05,cam.pitch+(e.clientY-drag[1])*0.01));drag=[e.clientX,e.clientY];draw()};
 cv.onpointerup=cv.onpointercancel=()=>{drag=null;cv.style.cursor='grab'};
 cv.onwheel=e=>{e.preventDefault();cam.dist=Math.min(2500,Math.max(350,cam.dist*(e.deltaY>0?1.1:0.9)));draw()};
 cv.ondblclick=()=>{Object.assign(cam,CAM0);draw()};
 addEventListener('resize',draw);
})();

const KEYS={KeyA:[0,1],KeyD:[0,-1],ArrowUp:[1,1],ArrowDown:[1,-1],KeyR:[2,-1],KeyT:[2,1],
 ArrowLeft:[3,-1],ArrowRight:[3,1],KeyW:[4,1],KeyS:[4,-1],KeyQ:[5,1],KeyE:[5,-1]};
const JOINT=[0,3,4,5];
const KEYALT={a:'KeyA',d:'KeyD',w:'KeyW',s:'KeyS',q:'KeyQ',e:'KeyE',r:'KeyR',t:'KeyT'};
const keyOf=e=>KEYS[e.code]?e.code:KEYALT[(e.key||'').toLowerCase()];
const held=new Map(), TAP_MS=200; let keyTimer=null, spdBusy=false, spdT=null, spdLocal=100, spdUntil=0;
const curSpd=()=>Date.now()<spdUntil?spdLocal:(S.spd||100);
const jogMs=()=>(C.jogTick||40)*100/curSpd();
function restartJog(){if(keyTimer){clearInterval(keyTimer);keyTimer=setInterval(keyTick,jogMs())}}
(()=>{const r=$('spd');
 r.onpointerdown=()=>spdBusy=true; r.onpointerup=r.onblur=()=>spdBusy=false;
 r.onkeydown=e=>e.preventDefault();
 r.oninput=()=>{spdLocal=+r.value;spdUntil=Date.now()+500;$('spdV').textContent=spdLocal+'%';
  clearTimeout(spdT);spdT=setTimeout(()=>send('spd '+spdLocal),60);restartJog()};
})();

function keyTick(){
 if(!held.size||S.play||S.estop)return;
 const d=[0,0,0,0,0,0],now=Date.now();
 for(const [k,h] of held){const [i,sg]=KEYS[k];
  if(i>3)d[i]+=sg*C.jogMm;
  else if(!h.n||now-h.at>=TAP_MS)d[i]+=sg*usSign(JOINT[i])*stepUs();
  h.n++}
 if(d.some(v=>v))send('mu '+d.join(' '));
}
function markKey(k,on){const e=document.querySelector(`kbd[data-k="${k}"]`);if(e)e.classList.toggle('dn',on)}
function stopKeys(){for(const k of held.keys())markKey(k,false);held.clear();clearInterval(keyTimer);keyTimer=null}
addEventListener('keydown',e=>{
 const k=keyOf(e),el=e.target; if(!k||!C||$('pageC').hidden||e.ctrlKey||e.metaKey||e.altKey)return;
 if(el&&el.tagName=='INPUT'&&el.type!='range')return;
 e.preventDefault(); if(held.has(k))return;
 held.set(k,{at:Date.now(),n:0}); markKey(k,true); keyTick();
 if(!keyTimer)keyTimer=setInterval(keyTick,jogMs());
});
addEventListener('keyup',e=>{const k=keyOf(e)||e.code;held.delete(k);markKey(k,false);if(!held.size)stopKeys()});
addEventListener('blur',stopKeys);

const SIM_CFG=null;
function makeSim(){
 const c=SIM_CFG, N=6, sv=c.servos, D=180/Math.PI, TK=c.tick||20, DT=TK/1000, P0=JSON.stringify(SIM_CFG);
 const LS={get:k=>{try{return JSON.parse(localStorage.getItem('robotarm_'+k))}catch(e){return null}},
  set:(k,v)=>{try{localStorage.setItem('robotarm_'+k,JSON.stringify(v));return true}catch(e){return false}}};
 const cl=(i,a)=>Math.min(sv[i].max,Math.max(sv[i].min,a));
 const usAt=(i,a)=>sv[i].pmin+(sv[i].pmax-sv[i].pmin)*a/180, degAt=(i,u)=>(u-sv[i].pmin)*180/(sv[i].pmax-sv[i].pmin), rate=i=>Math.abs(sv[i].pmax-sv[i].pmin)/180;
 const usInt=(i,a)=>Math.round(Math.min(2800,Math.max(400,usAt(i,a))));
 const rng=(i,a,b)=>{const s=sv[i];s.min=a;s.max=b;s.home=cl(i,s.home);s.park=cl(i,s.park);return 1};
 const cfgMsg=()=>{sv.forEach((s,i)=>{const a=usInt(i,s.min),b=usInt(i,s.max);
   Object.assign(s,{lo:Math.min(a,b),hi:Math.max(a,b),hu:usInt(i,s.home),pu:usInt(i,s.park),vu:Math.round(s.v*rate(i)),au:Math.round(s.acc*rate(i))})});
  return JSON.stringify({cfg:c})};
 const CAL={
  pul:(i,a,b)=>Math.min(a,b)>=300&&Math.max(a,b)<=3000&&Math.abs(b-a)>=200?(sv[i].pmin=Math.round(a),sv[i].pmax=Math.round(b),1):0,
  lim:(i,a,b)=>a>=0&&b<=180&&b-a>=5?rng(i,a,b):0,
  limUs:(i,lo,hi)=>{if(lo<400||hi>2800||hi-lo<50)return 0;const a=degAt(i,lo),b=degAt(i,hi);return rng(i,Math.min(a,b),Math.max(a,b))},
  map:(i,a,b)=>{const o={...sv[i]},r0=rate(i),s=sv[i];if(!CAL.pul(i,a,b))return 0;
   const mv=x=>degAt(i,o.pmin+(o.pmax-o.pmin)*x/180),lo=mv(o.min),hi=mv(o.max),k=r0/rate(i);
   Object.assign(s,{min:Math.min(lo,hi),max:Math.max(lo,hi),home:mv(o.home),park:mv(o.park),v:o.v*k,acc:o.acc*k});
   if(i>=1&&i<=3){c.zero[i-1]=mv(c.zero[i-1]);if(lo>hi)c.dir[i-1]=-c.dir[i-1]}
   return 1},
  home:(i,h)=>h>=sv[i].min&&h<=sv[i].max?(sv[i].home=h,1):0,
  vel:(i,v)=>v>=5&&v<=600?(sv[i].v=v,1):0,
  acc:(i,a)=>a>=10&&a<=5000?(sv[i].acc=a,1):0,
  osc:hz=>hz>=20e6&&hz<=30e6?(c.osc=Math.round(hz),1):0,
  kin:(k,z,d)=>k>=0&&k<=2&&Math.abs(z)<=360&&(d==1||d==-1)?(c.zero[k]=z,c.dir[k]=d,1):0,
  floor:z=>z>=-500&&z<=500?(c.floor=z,1):0,
  calm:v=>v==0||v==1||v==2?(c.calm=v,1):0,
  guard:v=>v==0||v==1?(c.guard=v,1):0,
  park:(i,v)=>v>=sv[i].min&&v<=sv[i].max?(sv[i].park=v,1):0,
  comp:v=>v==0||v==1?(c.comp.on=v,1):0,
  sag:(k,v)=>k>=0&&k<=2&&Math.abs(v)<=25?(c.comp.sag[k]=v,1):0,
  lin:(i,a,b)=>Math.abs(a)<=15&&Math.abs(b)<=15?(c.comp.lin[i]=[a,b],1):0,
  gap:(i,v)=>v>=0&&v<=6?(c.comp.gap[i]=v,1):0};
 const defaults=()=>{const d=JSON.parse(P0);d.servos.forEach((s,i)=>Object.assign(sv[i],s));c.osc=d.osc;c.zero=d.zero;c.dir=d.dir;c.floor=d.floor;c.comp=d.comp;c.calm=d.calm;c.guard=d.guard};
 const capture=()=>({u:sv.map((s,i)=>{const a=usInt(i,s.min),b=usInt(i,s.max);return[s.pmin,s.pmax,Math.min(a,b),Math.max(a,b),usInt(i,s.home),s.v*rate(i),s.acc*rate(i),usInt(i,s.park)]}),osc:c.osc,zero:[...c.zero],dir:[...c.dir],floor:c.floor,calm:c.calm,guard:c.guard,
  cmp:{on:c.comp.on,sag:[...c.comp.sag],lin:c.comp.lin.map(x=>[...x]),gap:[...c.comp.gap]}});
 const apply=b=>{defaults();
  if(b.u)b.u.forEach((s,i)=>{if(!CAL.pul(i,s[0],s[1]))return;CAL.limUs(i,s[2],s[3]);CAL.home(i,degAt(i,s[4]));CAL.vel(i,s[5]/rate(i));CAL.acc(i,s[6]/rate(i));CAL.park(i,degAt(i,s[7]))});
  else b.s.forEach((s,i)=>{CAL.pul(i,s[0],s[1]);CAL.lim(i,s[2],s[3]);CAL.home(i,s[4]);CAL.vel(i,s[5]);CAL.acc(i,s[6]);if(s[7]!==undefined)CAL.park(i,s[7])});
  CAL.osc(b.osc);for(let k=0;k<3;k++)CAL.kin(k,b.zero[k],b.dir[k]);CAL.floor(b.floor);if(b.calm!==undefined)CAL.calm(b.calm);if(b.guard!==undefined)CAL.guard(b.guard);
  const p=b.cmp;if(p&&Array.isArray(p.sag)&&Array.isArray(p.lin)&&Array.isArray(p.gap)){CAL.comp(p.on);p.sag.slice(0,3).forEach((v,k)=>CAL.sag(k,v));
   p.lin.slice(0,N).forEach((v,i)=>Array.isArray(v)&&CAL.lin(i,v[0],v[1]));p.gap.slice(0,N).forEach((v,i)=>CAL.gap(i,v))}};
 const loadCal=()=>{const b=LS.get('cal'),l=b&&(b.u||b.s);if(!Array.isArray(l)||l.length!=N||!Array.isArray(b.zero)||!Array.isArray(b.dir))return false;apply(b);return true};
 loadCal();
 let spd=Math.min(100,Math.max(c.spdMin||10,Math.round(+LS.get('spd')||100))), scale=spd/100;
 const vmax=i=>sv[i].v*scale, amax=i=>sv[i].acc*scale;
 const ax=sv.map((s,i)=>({pos:s.park,vel:0,vl:vmax(i),al:amax(i)}));
 let tgt=sv.map(s=>s.park), estop=0, rec=0, play=0, frames=[], lastRec=0, pi=0, nextAt=0, dirty=1, msg='';
 let cd=0, ps=0, saveReq=0, parking=0, spdDirty=0, spdAt=0, cfgDirty=0, prevMsg='', prevAt=-1e9;
 const saved=LS.get('path');
 if(Array.isArray(saved)&&saved.length&&saved.length<=3000&&saved.every(f=>f&&Array.isArray(f.u||f.a)&&(f.u||f.a).length==N)){frames=saved.map(f=>f.u?f:{u:f.a.map((v,i)=>usInt(i,v)),dt:f.dt});ps=1}
 const sock={readyState:1,send:m=>cmd(String(m).trim())};
 const notify=m=>{const now=performance.now();if(m==prevMsg&&now-prevAt<1000)return;prevMsg=m;prevAt=now;msg=m;dirty=1};
 const trapTime=(d,v,a)=>d<=0?0:d<=v*v/a?2*Math.sqrt(d/a):d/v+v/a;
 const brakeVel=(d,a)=>{const k=a*DT;return k*(Math.sqrt(0.25+2*d/(k*DT))-0.5)};
 const release=i=>{ax[i].vl=vmax(i);ax[i].al=amax(i)};
 const plan=()=>{const t=ax.map((a,i)=>trapTime(Math.abs(tgt[i]-a.pos),vmax(i),amax(i))),T=Math.max(...t);
  ax.forEach((a,i)=>{const s=t[i]>0?T/t[i]:1;a.vl=vmax(i)/s;a.al=amax(i)/(s*s)})};
 const step=i=>{const a=ax[i],s0=sv[i],d=tgt[i]-a.pos;
  if(d==0&&a.vel==0)return 0;
  const vDes=Math.sign(d)*Math.min(a.vl,brakeVel(Math.abs(d),a.al));
  const dv=(vDes*a.vel<0||Math.abs(vDes)<Math.abs(a.vel)?s0.acc:a.al)*DT;
  a.vel+=Math.min(dv,Math.max(-dv,vDes-a.vel));
  const s=a.vel*DT;
  if(s*d>=0&&Math.abs(s)>=Math.abs(d)&&Math.abs(a.vel)<=2*s0.acc*DT){a.pos=tgt[i];a.vel=0}else a.pos+=s;
  if((a.pos<s0.min&&a.vel<0)||(a.pos>s0.max&&a.vel>0)){a.pos=Math.min(s0.max,Math.max(s0.min,a.pos));a.vel=0}
  return 1};
 const stopPoint=i=>{const a=ax[i],v=Math.abs(a.vel),p=a.pos+Math.sign(a.vel)*(v*v/(2*sv[i].acc)+v*DT/2);
  return cl(i,a.vel>0?Math.ceil(p):a.vel<0?Math.floor(p):p)};
 const settled=()=>ax.every((a,i)=>a.pos==tgt[i]&&a.vel==0);
 const J=(k,s)=>c.dir[k]*(s-c.zero[k]);
 const lowZ=(s,e,w)=>{const t1=J(0,s)/D,t12=t1+J(1,e)/D,t123=t12+J(2,w)/D,zw=c.L[0]+c.L[1]*Math.sin(t1)+c.L[2]*Math.sin(t12);
  return Math.min(zw,zw+c.tip*Math.sin(t123))};
 const lowNow=()=>lowZ(ax[1].pos,ax[2].pos,ax[3].pos);
 const floorOk=to=>{const lim=Math.min(c.floor,lowNow())-0.01,keep=ax.map(a=>({...a})),t0=tgt;let ok=true;
  tgt=to;plan();
  for(let k=0;k<3000&&ok;k++){let mv=0;for(let i=0;i<N;i++)mv|=step(i);ok=lowNow()>=lim;if(!mv)break}
  ax.forEach((a,i)=>Object.assign(a,keep[i]));tgt=t0;return ok};
 const record=()=>{if(!rec)return;const now=performance.now();
  const u=tgt.map((v,i)=>usInt(i,v));
  if(frames.length&&now-lastRec<50){frames[frames.length-1].u=u;return}
  if(frames.length>=3000){rec=0;notify('Day bo nho lo trinh, da dung luu');return}
  frames.push({u,dt:frames.length?Math.round(Math.min(Math.round(now-lastRec),60000)*scale):0});lastRec=now};
 const setT=a=>{const t=a.map((v,i)=>cl(i,v));if(t.every((v,i)=>v==tgt[i]))return true;
  if(c.guard&&!floorOk(t)){notify('Chan: dau kep xuong thap hon gioi han mat ban');return false}
  tgt=t;plan();dirty=1;record();return true};
 const holdHere=()=>ax.forEach((a,i)=>{tgt[i]=cl(i,a.pos);a.pos=tgt[i];a.vel=0;release(i)});
 const stopPlay=()=>{play=0;for(let i=0;i<N;i++){tgt[i]=stopPoint(i);release(i)}};
 const setPlay=f=>{const t=f.u.map((v,i)=>cl(i,degAt(i,v)));
  if(c.guard&&!floorOk(t)){stopPlay();notify('Lo trinh cham gioi han mat ban - da dung phat');return false}
  tgt=t;plan();dirty=1;return true};
 const gap=i=>Math.round(frames[i].dt/scale);
 const setSpeed=p=>{spd=Math.min(100,Math.max(c.spdMin||10,Math.round(p)));scale=spd/100;plan();dirty=1};
 const applyLimits=()=>{tgt=tgt.map((v,i)=>cl(i,v));plan()};
 const remap=(i,a,b)=>{const at=usAt(i,ax[i].pos),go=usAt(i,tgt[i]);if(!CAL.map(i,a,b))return 0;
  ax[i].pos=degAt(i,at);ax[i].vel=0;tgt[i]=cl(i,degAt(i,go));plan();return 1};
 const jogTo=(i,from,du)=>{const u=Math.round(usAt(i,from)),p=usAt(i,ax[i].pos),L=Math.max(Math.abs(du),100);
  return degAt(i,du>0?Math.max(u,Math.min(u+du,Math.round(p+L))):Math.min(u,Math.max(u+du,Math.round(p-L))))};
 const fit=(i,a)=>a<sv[i].min-.5||a>sv[i].max+.5?NaN:cl(i,a);
 const fkr=a=>{const t1=J(0,a[1])/D,t2=J(1,a[2])/D,t3=J(2,a[3])/D,[,L1,L2,L3]=c.L;
  return{r:L1*Math.cos(t1)+L2*Math.cos(t1+t2)+L3*Math.cos(t1+t2+t3),z:L1*Math.sin(t1)+L2*Math.sin(t1+t2)+L3*Math.sin(t1+t2+t3),phi:t1+t2+t3}};
 const ikSolve=(from,dr,dz)=>{const[,L1,L2,L3]=c.L;let{r,z,phi}=fkr(from);r+=dr;z+=dz;
  const wr=r-L3*Math.cos(phi),wz=z-L3*Math.sin(phi),c2=(wr*wr+wz*wz-L1*L1-L2*L2)/(2*L1*L2);
  if(c2<-1||c2>1)return null;
  const cur2=J(1,from[2]);let best=null,bc=1e9;
  for(const sg of[1,-1]){const t2=sg*Math.acos(c2),t1=Math.atan2(wz,wr)-Math.atan2(L2*Math.sin(t2),L1+L2*Math.cos(t2)),t3=phi-t1-t2;
   const cand=[...from];cand[1]=fit(1,c.zero[0]+t1*D/c.dir[0]);cand[2]=fit(2,c.zero[1]+t2*D/c.dir[1]);cand[3]=fit(3,c.zero[2]+t3*D/c.dir[2]);
   if(cand.some(isNaN))continue;
   const cost=Math.abs(t2*D-cur2);if(cost<bc){bc=cost;best=cand}}
  return best};
 const ikStep=(t,dr,dz,jog)=>{for(const k of[1,.5,.25]){let r=ikSolve(t,dr*k,dz*k);if(!r)continue;
  const o=jog?Math.max(...[1,2,3].map(i=>Math.abs(r[i]-t[i])/(sv[i].v*c.jogTick/1000))):0;
  if(o>1)r=ikSolve(t,dr*k/o,dz*k/o)||r;return r}return null};
 const calCmd=l=>{let m,ok=0;
  if(l=='cal_save'){if(LS.set('cal',capture())){cd=0;notify('Da luu hieu chinh vao ESP32')}else notify('Loi ghi flash - chua luu duoc');dirty=1;return}
  if(l=='cal_load'||l=='cal_default'){const def=l=='cal_default';if(def||!loadCal())defaults();applyLimits();
   cd=def?1:0;cfgDirty=1;dirty=1;notify(def?'Da nap so trong code - bam Luu de giu':'Da doc lai ban hieu chinh da luu');return}
  if(m=l.match(/^calg\s+(\w+)\s+(-?[\d.]+)(?:\s+(-?[\d.]+))?(?:\s+(-?[\d.]+))?/)){const k=m[1],x=+m[2];
   if(k=='osc')ok=CAL.osc(x);else if(k=='kin'&&m[4]!==undefined)ok=CAL.kin(Math.trunc(x),+m[3],+m[4]);else if(k=='floor')ok=CAL.floor(x);else if(k=='calm')ok=CAL.calm(x);else if(k=='guard')ok=CAL.guard(x);
   else if(k=='comp')ok=CAL.comp(x);else if(k=='sag'&&m[3]!==undefined)ok=CAL.sag(Math.trunc(x),+m[3])}
  else if(m=l.match(/^cal(u?)\s+(-?\d+)\s+(\w+)\s+(-?[\d.]+)(?:\s+(-?[\d.]+))?/)){const us=!!m[1],i=+m[2],k=m[3],y=+m[5],two=m[5]!==undefined;let x=+m[4];
   if(i>=0&&i<N){if(k=='pul'&&two)ok=us?remap(i,x,y):CAL.pul(i,x,y);else if(k=='lim'&&two){ok=us?CAL.limUs(i,x,y):CAL.lim(i,x,y);if(ok)applyLimits()}
    else if(k=='home'||k=='park'){const hm=k=='home';if(us)x=degAt(i,x);
     if(x>=sv[i].min&&x<=sv[i].max){const p=sv.map(s=>hm?s.home:s.park);p[i]=x;
      if(c.guard&&lowZ(p[1],p[2],p[3])<c.floor-0.01){notify(hm?'Tu the mac dinh nay lam dau kep thap hon mat ban':'Tu the park nay lam dau kep thap hon mat ban');cfgDirty=1;dirty=1;return}}
     ok=CAL[k](i,x)}
    else if(k=='vel'||k=='acc'){ok=CAL[k](i,us?x/rate(i):x);if(ok)plan()}
    else if(k=='lin'&&two)ok=CAL.lin(i,x,y);else if(k=='gap')ok=CAL.gap(i,x)}}
  if(ok)cd=1;else notify('Gia tri hieu chinh khong hop le: '+l);
  cfgDirty=1;dirty=1};
 function cmd(l){
  if(!l||l=='hb')return;const c0=l[0];let m;
  if(l=='estop'){estop=1;rec=0;play=0;parking=0;holdHere();notify('DUNG KHAN CAP - servo da tha long');return}
  if(l=='resume'){if(!estop)return;estop=0;notify('Tiep tuc - servo giu goc lenh cuoi');return}
  if(m=l.match(/^spd\s+(-?\d+)/)){setSpeed(+m[1]);spdDirty=1;spdAt=performance.now();return}
  if(l.startsWith('cal')){if(play){notify('Dang phat lai - dung phat truoc khi hieu chinh');return}calCmd(l);return}
  const isMove=c0=='s'||c0=='j'||c0=='u'||l.startsWith('ik')||l.startsWith('mu')||l=='home'||l=='park'||l=='play';
  if(estop&&isMove){notify('Dang dung khan cap - bam Tiep tuc truoc');return}
  if(play&&isMove&&l!='home'&&l!='park')return;
  if(isMove)parking=0;
  if(m=l.match(/^mu((?:\s+-?[\d.]+){6})$/)){const d=m[1].trim().split(/\s+/).map(Number);let t=[...tgt],ik=!!(d[4]||d[5]);
   if(ik){const r=ikStep(t,d[4],d[5],1);if(r)t=r;else{notify('Ngoai tam voi / vuot gioi han khop');ik=false}}
   const plain=[...tgt];for(const p of[t,plain])JOINT.forEach((i,k)=>{if(d[k])p[i]=jogTo(i,p[i],d[k])});
   if(!setT(t)&&ik)setT(plain)}
  else if(m=l.match(/^ik\s*(-?[\d.]+)\s+(-?[\d.]+)/)){const r=ikStep(tgt,+m[1],+m[2]);if(r)setT(r);else notify('Ngoai tam voi / vuot gioi han khop')}
  else if(m=l.match(/^([sju])(\d+)\s+(-?[\d.]+)/)){const ch=+m[2],x=+m[3];if(ch>=N){notify('Kenh khong hop le');return}
   const a=[...tgt];a[ch]=m[1]=='u'?degAt(ch,x):m[1]=='s'?x:tgt[ch]+x;setT(a)}
  else if(l=='home'){if(play)stopPlay();if(setT(sv.map(s=>s.home)))notify('Ve tu the mac dinh')}
  else if(l=='park'){if(play)stopPlay();if(setT(sv.map(s=>s.park))){parking=1;notify('Dang ve tu the park')}}
  else if(l=='rec_start'){if(play)return;frames=[];rec=1;lastRec=0;ps=0;saveReq=0;record();notify('Bat dau luu lo trinh')}
  else if(l=='rec_stop'){if(!rec)return;rec=0;notify('Da luu tam '+frames.length+' diem - bam Luu vao ESP32 de giu khi tat nguon')}
  else if(l=='path_save'){if(rec||play){notify('Dung luu / dung phat truoc khi luu vao ESP32');return}if(!frames.length){notify('Chua co lo trinh');return}saveReq=1}
  else if(l=='play'){if(rec){notify('Dung luu truoc khi phat');return}if(!frames.length){notify('Chua co lo trinh');return}
   play=1;pi=0;if(setPlay(frames[0]))notify('Phat lai lo trinh')}
  else if(l=='play_stop'){if(play){stopPlay();notify('Dung phat lai')}}
  else notify('Khong hieu lenh: '+l);
  dirty=1}
 const updPlay=now=>{if(!play)return;
  if(!pi){if(!settled())return;pi=1;if(pi<frames.length)nextAt=now+gap(1);dirty=1;return}
  if(pi<frames.length){if(now<nextAt)return;if(!setPlay(frames[pi]))return;pi++;if(pi<frames.length)nextAt+=gap(pi);return}
  if(settled()){play=0;notify('Phat xong')}};
 const savePending=now=>{
  if(spdDirty&&now-spdAt>=1000){spdDirty=0;LS.set('spd',spd)}
  if(saveReq&&!rec&&!play&&settled()){saveReq=0;ps=LS.set('path',frames)?1:0;notify(ps?'Da luu lo trinh vao ESP32 ('+frames.length+' diem)':'Loi luu lo trinh vao flash');dirty=1}
  if(parking&&settled()){parking=0;notify('Da ve tu the park - co the tat nguon')}};
 const off=Array(N).fill(0),side=Array(N).fill(0);
 const compT=(q,g,i)=>{const p=c.comp;if(!p.on)return 0;let t=linAt(p,i,q[i])+side[i]*p.gap[i]/2;if(i>=1&&i<=3)t+=p.sag[i-1]*g[i-1]/c.dir[i-1];return t};
 const compUpd=()=>{const q=ax.map(a=>a.pos),g=gravN(c,q),lim=60*DT;
  for(let i=0;i<N;i++){const v=ax[i].vel;if(v>0)side[i]=1;else if(v<0)side[i]=-1;
   const d=compT(q,g,i)-off[i];if(Math.abs(d)>1e-4){off[i]+=Math.min(lim,Math.max(-lim,d));dirty=1}}};
 {const q=ax.map(a=>a.pos),g=gravN(c,q);for(let i=0;i<N;i++)off[i]=compT(q,g,i)}
 let last=performance.now(), lag=0, pushed=-1e9;
 setInterval(()=>{
  const now=performance.now();lag=Math.min(lag+now-last,5*TK);last=now;
  updPlay(now);
  for(;lag>=TK;lag-=TK)if(!estop){for(let i=0;i<N;i++)if(step(i))dirty=1;compUpd()}
  savePending(now);
  if(!sock.onmessage)return;
  if(cfgDirty){cfgDirty=0;sock.onmessage({data:cfgMsg()})}
  if(dirty&&now-pushed>=30){pushed=now;dirty=0;const f=fkr(ax.map(x=>x.pos));
   sock.onmessage({data:JSON.stringify({u:ax.map((x,i)=>usInt(i,x.pos)),ut:tgt.map((v,i)=>usInt(i,v)),a:ax.map(x=>Math.round(x.pos)),t:tgt.map(Math.round),rec,play,estop,pca:1,n:frames.length,pi,ps,spd,cd,co:ax.map((a,i)=>Math.round((Math.min(sv[i].max,Math.max(sv[i].min,a.pos+off[i]))-a.pos)*10)/10),park:parking,ota:0,r:Math.round(f.r),z:Math.round(f.z+c.L[0]),msg})});msg=''}
 },TK/2);
 setTimeout(()=>{sock.onopen&&sock.onopen();sock.onmessage({data:cfgMsg()});dirty=1},0);
 return sock;
}

let lastRx=0, linkOk=false, you='', LK=null, otaWait=null, hbAt=0, reload=()=>location.reload();
function hb(){if(SIM_CFG||!ws||ws.readyState!=1)return;const n=Date.now();if(n-hbAt<250)return;hbAt=n;ws.send('hb')}
function setLink(ok){
 linkOk=ok; const c=$('conn');
 c.textContent=SIM_CFG?'Mô phỏng (không có ESP32)':ok?'Đã kết nối':'Mất kết nối'; c.className=ok?'ok':'';
 $('lost').hidden=ok||!!SIM_CFG; renderLink();
}
function renderLink(){
 const w=$('wifi'); if(SIM_CFG||!LK){w.textContent='';return}
 if(!linkOk){w.textContent='WiFi '+LK.ssid;return}
 const me=(LK.sta||[]).find(x=>x[0]==you), q=r=>r>=-55?'mạnh':r>=-70?'trung bình':'yếu';
 w.textContent=`WiFi ${LK.ssid}`+(me?` · sóng ${me[1]} dBm (${q(me[1])})`:'')+` · ${LK.n} thiết bị`;
}
function connect(){
 const s=SIM_CFG?makeSim():new WebSocket(`ws://${location.host}/ws`); ws=s;
 s.onopen=()=>{lastRx=Date.now();setLink(true)};
 s.onclose=()=>{if(ws!=s)return;ws=null;setLink(false);setTimeout(connect,1500)};
 s.onmessage=e=>{if(ws!=s)return;lastRx=Date.now();hb();if(!linkOk)setLink(true);
  const m=JSON.parse(e.data);
  if(m.you){you=m.you;renderLink();return}
  if(m.wifi){LK=m.wifi;renderLink();return}
  if(m.res)return;
  if(m.cfg){const first=!C,fresh=!first&&m.cfg.build!=C.build;C=m.cfg;if(first)build();else applyCfg();
   if(otaWait!==null){const t=C.build!=otaWait?`Đã chạy bản mới (build ${C.build}).`:`ESP32 đã khởi động lại (build không đổi: ${C.build}).`;$('uSt').textContent=t;otaWait=null;
    if(fresh)try{sessionStorage.setItem('robotarm_new',t)}catch(e){}}
   if(fresh)reload();
   return}
  if(!C)return;
  showMsg(m.msg); S=m; S.a=S.u.map((v,i)=>degOf(i,v)); S.t=S.ut.map((v,i)=>degOf(i,v)); render()};
}
setInterval(()=>{
 if(SIM_CFG||!ws||ws.readyState!=1)return;
 hb();
 if(Date.now()-lastRx>2500){const old=ws;ws=null;setLink(false);try{old.close()}catch(e){}setTimeout(connect,500)}
},300);
connect();
</script></body></html>
)HTML";
