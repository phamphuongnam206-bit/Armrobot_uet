<script>
(async()=>{
const out=[],fail=[];const log=(...a)=>out.push(a.join(' '));const chk=(c,s)=>{if(!c)fail.push(s)};
const sleep=ms=>new Promise(r=>setTimeout(r,ms));const now=()=>performance.now();
let H=[];const orig=ws.onmessage;
ws.onmessage=e=>{orig(e);const m=JSON.parse(e.data);if(m.a)H.push({t:now(),a:[...m.a],tt:[...m.t],u:[...m.u],ut:[...m.ut],play:m.play,rec:m.rec,n:m.n,ps:m.ps,be:m.be,park:m.park,co:[...m.co],msg:m.msg})};
const last=()=>H[H.length-1];
const waitSettle=async(max=8000)=>{const t0=now();while(now()-t0<max){await sleep(20);const s=last();if(s&&s.t>t0+5&&s.u.every((v,i)=>v==s.ut[i])&&!s.play)return now()-t0}return -1};
const msgs=t0=>H.filter(h=>h.t>=t0&&h.msg).map(h=>h.msg);
const uniq=t0=>[...new Set(msgs(t0))].join(' | ');
const put=(id,v)=>{const e=$(id);e.value=v;e.dispatchEvent(new Event('input'));e.dispatchEvent(new Event('change'))};
const lowZ=a=>{const D=Math.PI/180,J=(k,s)=>C.dir[k]*(s-C.zero[k])*D,t1=J(0,a[1]),t12=t1+J(1,a[2]),t123=t12+J(2,a[3]),zw=C.L[0]+C.L[1]*Math.sin(t1)+C.L[2]*Math.sin(t12);return Math.min(zw,zw+C.tip*Math.sin(t123))};
const same=(a,b)=>a.join()==b.join();
const DEF=JSON.parse([...document.scripts].map(x=>x.text).join('\n').match(/const SIM_CFG=(.*?);\n/)[1]);
const P0D=DEF.servos.map(x=>x.pu);
const PARK=P0D.map((v,i)=>i==3?1556:v);
const usOfDef=(i,a)=>Math.round(DEF.servos[i].pmin+(DEF.servos[i].pmax-DEF.servos[i].pmin)*a/180);
const RUN=location.hash=='#3'?3:location.hash=='#2'?2:1;
await sleep(400);
if(RUN==1){
 log('A) Khoi dong va dau trang (mo phong)');
 log(`   khoi dong o ${last().u.join('/')} us, dau trang "${$('conn').textContent}", bang mat ket noi an=${$('lost').hidden}, o WiFi "${$('wifi').textContent}"`);
 chk(same(last().u,P0D),'khong khoi dong o park mac dinh');
 chk($('conn').textContent=='Mô phỏng (không có ESP32)'&&$('lost').hidden&&$('wifi').textContent=='','dau trang mo phong');
 let t0=now();send('hb');await sleep(200);chk(!msgs(t0).length,'hb sinh tin nhan');

 log('B) Luu lo trinh kieu B');
 t0=now();send('rec_start');await sleep(400);send('s0 70');await sleep(400);send('s0 110');await sleep(200);
 send('path_save');await sleep(100);
 send('rec_stop');await waitSettle();
 log(`   tin: ${uniq(t0)}`);
 chk(msgs(t0).includes('Dung luu / dung phat truoc khi luu vao ESP32'),'path_save khi dang luu khong bi chan');
 chk(msgs(t0).includes('Da luu tam 3 diem - bam Luu vao ESP32 de giu khi tat nguon'),'tin dung luu');
 await sleep(2500);
 log(`   2.5 s sau: da luu=${last().ps}, flash=${localStorage.getItem('robotarm_path')===null?'trong':'co'}, nut "${$('bPath').textContent}" ${$('bPath').disabled?'(khoa)':'(bam duoc)'}`);
 log(`   dong trang thai: "${[...$('status').children].map(e=>e.textContent).find(s=>/Lộ trình/.test(s))}"`);
 chk(last().ps==0&&localStorage.getItem('robotarm_path')===null,'tu luu vao flash');
 chk(/chưa lưu vào ESP32, tắt nguồn sẽ mất/.test($('status').textContent),'khong bao chua luu');
 chk(!$('bPath').disabled&&$('bPath').textContent=='💾 Lưu vào ESP32','nut luu');
 send('play');await sleep(150);t0=now();send('path_save');await sleep(150);
 chk(msgs(t0).includes('Dung luu / dung phat truoc khi luu vao ESP32')&&$('bPath').disabled,'path_save khi dang phat');
 send('play_stop');await waitSettle();

 log('C) Park / mac dinh duoi mat ban (bat chan)');
 tab('H');await sleep(50);put('gG',1);await sleep(100);
 const u15=usOfDef(1,15),e90=usOfDef(2,90),e15=usOfDef(2,15);
 put('cq2',e90);await sleep(150);
 put('cq3',1556);await sleep(150);chk(C.servos[3].pu==1556,'dat park co tay');
 t0=now();put('cq1',u15);await sleep(150);put('cq2',e15);await sleep(150);
 log(`   park vai 15 do (dau kep ${lowZ([0,15,90,100]).toFixed(0)} mm) -> ${C.servos[1].pu} us; them khuyu 15 do (${lowZ([0,15,15,100]).toFixed(0)} mm) -> ${C.servos[2].pu} us, o nhap ve ${$('cq2').value} | tin: ${uniq(t0)}`);
 chk(C.servos[1].pu==u15&&C.servos[2].pu==e90&&+$('cq2').value==e90&&msgs(t0).includes('Tu the park nay lam dau kep thap hon mat ban'),'park duoi mat ban khong bi chan');
 put('cq1',P0D[1]);await sleep(150);put('cq2',P0D[2]);await sleep(150);
 t0=now();put('ch1',u15);await sleep(150);put('ch2',e15);await sleep(150);
 log(`   mac dinh vai 15 do -> ${C.servos[1].hu} us; them khuyu 15 do -> ${C.servos[2].hu} us, o nhap ve ${$('ch2').value} | tin: ${uniq(t0)}`);
 chk(C.servos[1].hu==u15&&C.servos[2].hu==DEF.servos[2].hu&&+$('ch2').value==DEF.servos[2].hu&&msgs(t0).includes('Tu the mac dinh nay lam dau kep thap hon mat ban'),'mac dinh duoi mat ban khong bi chan');
 put('ch1',DEF.servos[1].hu);await sleep(150);
 tab('C');await sleep(50);

 log('D) Lenh park');
 send('s0 30');send('s1 120');await waitSettle();
 t0=now();$('bPark').click();await sleep(150);
 const during=$('bPark').textContent,dp=last().park;
 await waitSettle();await sleep(150);
 log(`   tu 30/120/90/90 bam Park: nut "${during}" -> ve ${last().u.join('/')} us, nut "${$('bPark').textContent}" | tin: ${uniq(t0)}`);
 chk(during=='⏏ Đang về park...'&&dp==1,'nut dang ve park');
 chk(same(last().u,PARK)&&last().park==0&&$('bPark').textContent=='⏏ Park','khong ve park');
 chk(msgs(t0).includes('Da ve tu the park - co the tat nguon'),'khong bao da ve park');
 send('s0 40');await waitSettle();
 t0=now();send('park');await sleep(100);send('s0 20');await waitSettle();await sleep(150);
 log(`   park roi ra lenh khac giua chung: de ve ${last().a[0]}, tin: ${uniq(t0)}`);
 chk(last().a[0]==20&&!msgs(t0).includes('Da ve tu the park - co the tat nguon'),'lenh khac khong huy park');
 send('play');await sleep(250);t0=now();$('bPark').click();await sleep(100);
 const pl=last().play;await waitSettle();await sleep(150);
 log(`   bam Park khi dang phat lai: phat=${pl} -> ve ${last().u.join('/')} us | tin: ${uniq(t0)}`);
 chk(pl==0&&same(last().u,PARK)&&msgs(t0).includes('Da ve tu the park - co the tat nguon'),'park khi dang phat');

 log('E) Chan mat ban theo quy dao that');
 put('gZ',-500);send('cal 1 pul 500 2400');send('cal 1 lim 15 165');send('cal 2 pul 500 2400');send('cal 2 lim 15 165');await sleep(100);
 send('s1 146');await waitSettle();send('s2 135');await waitSettle();send('s3 163');await waitSettle();
 send('cal 1 home 160');send('cal 2 home 165');send('cal 3 home 47');await sleep(150);
 chk(Math.abs(C.servos[1].home-160)<1e-6&&Math.abs(C.servos[2].home-165)<1e-6&&Math.abs(C.servos[3].home-47)<1e-6,'dat mac dinh thu');
 const from=last().tt.slice(1,4),to=[160,165,47];
 let line=1e9;for(let k=0;k<=400;k++){const u=k/400;line=Math.min(line,lowZ([0,...from.map((f,j)=>f+(to[j]-f)*u)]))}
 put('gZ',-55);await sleep(100);
 t0=now();send('home');await sleep(300);
 log(`   ${from.join('/')} -> ${to.join('/')} (hai dau ${lowZ([0,...from]).toFixed(1)} / ${lowZ([0,...to]).toFixed(1)} mm)`);
 log(`   cach cu (duong thang): thap nhat ${line.toFixed(1)} mm -> se cho qua voi gioi han -55`);
 log(`   cach moi, gioi han -55: dich ${last().tt.slice(1,4).join('/')} | tin: ${uniq(t0)}`);
 chk(line>-55,'tinh sai duong thang');
 chk(same(last().tt.slice(1,4),from)&&msgs(t0).includes('Chan: dau kep xuong thap hon gioi han mat ban'),'quy dao that khong bi chan');
 put('gZ',-60);await sleep(100);
 t0=now();send('home');let mn=1e9;
 while(now()-t0<8000){await sleep(20);const s=last();mn=Math.min(mn,lowZ(s.u.map((v,i)=>degOf(i,v))));if(s.t>t0+60&&same(s.u,s.ut))break}
 log(`   gioi han -60: chay, toi ${last().a.slice(1,4).join('/')}; thap nhat tinh tu xung bao ve ${mn.toFixed(1)} mm`);
 chk(same(last().a.slice(1,4),to)&&mn>=-60.5,'gioi han -60');
 put('gZ',-500);await sleep(100);
 send('cal 1 home 90');send('cal 2 home 90');send('cal 3 home 90');await sleep(150);
 send('home');await waitSettle();put('gZ',10);await sleep(100);
 chk(C.floor==10&&same(last().a.slice(1,4),[90,90,90]),'tra lai mac dinh');
 for(const i of[1,2]){const d=DEF.servos[i];send(`cal ${i} pul ${d.pmin} ${d.pmax}`);send(`cal ${i} lim ${d.min} ${d.max}`)}
 await sleep(150);chk([1,2].every(i=>C.servos[i].lo==DEF.servos[i].lo&&C.servos[i].hi==DEF.servos[i].hi&&C.servos[i].pu==DEF.servos[i].pu),'tra lai dai xung');

 log('F) Kep goc xuat trong min/max');
 send('calg comp 1');send('cal 0 gap 6');await sleep(100);
 send('s0 160');await waitSettle();await sleep(250);const c1=last().co[0],l1=$('lo0').textContent;
 send('s0 180');await waitSettle();await sleep(250);const c2=last().co[0],l2=$('lo0').textContent;
 send('s0 178');await waitSettle();await sleep(250);const c3=last().co[0];
 send('s0 0');await waitSettle();await sleep(250);const c4=last().co[0];
 log(`   de, khe ho 6 do: o 160 di len bu ${c1} (o hien "${l1}"), o 180=max bu ${c2} (o hien "${l2}"), o 178 di xuong bu ${c3}, o 0=min bu ${c4}`);
 chk(c1==3&&c2==0&&c3==-3&&c4==0,'kep goc xuat');
 send('cal 0 gap 0');send('home');await waitSettle();

 log('F2) Chong rung de');
 tab('H');await sleep(50);
 const k1=$('gC').value;put('gC',0);await sleep(100);const k2=C.calm;put('gC',2);await sleep(100);
 log(`   mac dinh muc ${k1}, chon 0 -> ${k2}, chon 2 -> ${C.calm} (o hien "${$('gC').selectedOptions[0].textContent}")`);
 chk(k1=='1'&&k2==0&&C.calm==2&&$('gC').value=='2'&&last().be===undefined,'chon muc chong rung de');
 tab('C');await sleep(50);

 log('G) Tab Cap nhat (mo phong)');
 tab('U');await sleep(50);
 log(`   build "${$('uBuild').textContent}", con trong ${$('uFree').textContent}`);
 chk(!$('pageU').hidden&&$('uBuild').textContent=='(bản mô phỏng)'&&$('uFree').textContent=='1.280 KB','thong tin OTA');
 const w1=$('uWarn').textContent;send('cal_save');await sleep(150);const w2=$('uWarn').textContent;
 log(`   canh bao: "${w1}"`);log(`   sau khi luu hieu chinh: "${w2}"`);
 chk(w1=='⚠ Nạp xong ESP32 khởi động lại: lộ trình 3 điểm chưa lưu vào ESP32 và hiệu chỉnh chưa lưu sẽ mất. Lưu trước rồi hãy nạp.'&&w2=='⚠ Nạp xong ESP32 khởi động lại: lộ trình 3 điểm chưa lưu vào ESP32 sẽ mất. Lưu trước rồi hãy nạp.','canh bao chua luu');
 $('uGo').click();await sleep(100);
 log(`   bam Nap: "${$('uSt').textContent}"`);
 chk($('uSt').textContent.startsWith('Đây là bản mô phỏng'),'nut nap trong mo phong');
 tab('C');await sleep(50);
 send('cal_save');await sleep(150);chk(last().ps==0,'cal_save dung vao lo trinh');
}else if(RUN==2){
 log('H) Mo lai trang (= tat/bat nguon), lo trinh chua bam Luu');
 log(`   khoi dong o ${last().u.join('/')} us, lo trinh ${last().n} diem`);
 chk(same(last().u,PARK),'khong khoi dong o park da luu');
 chk(last().n==0&&last().ps==0,'lo trinh chua bam luu ma van con');
 log(`   muc chong rung de da luu: ${C.calm}, o hien ${$('gC').value}`);
 chk(C.calm==2&&$('gC').value=='2','muc chong rung de khong duoc luu');
 let t0=now();send('rec_start');await sleep(300);send('s0 60');await sleep(300);send('s0 120');await sleep(200);send('rec_stop');await waitSettle();
 t0=now();$('bPath').click();await sleep(60);const busy=$('bPath').disabled;await waitSettle();await sleep(300);
 log(`   bam Luu vao ESP32: ${uniq(t0)} | nut "${$('bPath').textContent}" ${$('bPath').disabled?'(khoa)':''}`);
 chk(last().ps==1&&msgs(t0).includes('Da luu lo trinh vao ESP32 (3 diem)'),'luu vao ESP32');
 chk($('uWarn').textContent=='','canh bao van con sau khi luu');
 chk($('bPath').disabled&&$('bPath').textContent=='✓ Đã lưu vào ESP32'&&/\(đã lưu vào ESP32\)/.test($('status').textContent),'nut / trang thai da luu');
}else{
 log('I) Mo lai lan nua');
 log(`   khoi dong o ${last().u.join('/')} us, lo trinh ${last().n} diem (da luu: ${last().ps})`);
 chk(same(last().u,PARK)&&last().n==3&&last().ps==1,'lo trinh da luu bi mat');
 const t0=now();send('play');await waitSettle(10000);
 chk(msgs(t0).includes('Phat xong'),'khong phat duoc lo trinh da luu');
 log('   phat lai: xong');
}
log(fail.length?'KET QUA: LOI -> '+fail.join('; '):'KET QUA: TAT CA DAT');
const pre=document.createElement('pre');pre.id='out';pre.textContent=out.join('\n');document.body.appendChild(pre);
})();
</script>
