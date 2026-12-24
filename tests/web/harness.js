<script>
(async()=>{
const out=[],fail=[];const log=(...a)=>out.push(a.join(' '));const chk=(c,s)=>{if(!c)fail.push(s)};
const sleep=ms=>new Promise(r=>setTimeout(r,ms));const now=()=>performance.now();
let H=[];const orig=ws.onmessage;
ws.onmessage=e=>{orig(e);const m=JSON.parse(e.data);if(m.a)H.push({t:now(),a:[...m.a],tt:[...m.t],u:[...m.u],ut:[...m.ut],play:m.play,estop:m.estop,pi:m.pi,msg:m.msg})};
const last=()=>H[H.length-1];
const waitSettle=async(max=6000)=>{const t0=now();while(now()-t0<max){await sleep(20);const s=last();if(s&&s.t>t0+5&&s.u.every((v,i)=>v==s.ut[i])&&!s.play)return now()-t0}return -1};
const arrive=(i,tg,from)=>{let t=-1;for(const h of H){if(h.t<from)continue;if(h.a[i]==tg){if(t<0)t=h.t}else t=-1}return t<0?-1:t-from};
const vpeak=(i,from,win=400)=>{const hs=H.filter(h=>h.t>=from);let v=0;for(const h of hs){const g=hs.find(x=>x.t>=h.t+win);if(g)v=Math.max(v,Math.abs(g.a[i]-h.a[i])/(g.t-h.t)*1000)}return v};
await sleep(300);
chk(C&&C.tick==20&&C.servos[1].vu==787,'cfg tick/v');
log('0) Khoi dong: a=',last().a.join(','),' t=',last().tt.join(','));
chk(last().u.join()==C.servos.map(s=>s.pu).join(),'khoi dong khong o park');
send('home');await waitSettle();

let t0=now();send('s1 30');await waitSettle();
const ta=arrive(1,30,t0)/1000,vp=vpeak(1,t0);
log(`1) Vai 90->30: toi sau ${ta.toFixed(2)} s (ly thuyet 1.30 s) | toc do dinh ~${vp.toFixed(0)} do/s (gioi han 60)`);
chk(Math.abs(ta-1.30)<0.12,'thoi gian vai');chk(vp<=68,'toc do vai');
const mono=(i,from,dir)=>{let p=null,ok=true;for(const h of H){if(h.t<from)continue;if(p!==null&&(h.a[i]-p)*dir<0)ok=false;p=h.a[i]}return ok};
chk(mono(1,t0,-1),'vai dao chieu');

send('home');await waitSettle();
t0=now();send('s0 30');send('s2 45');send('s5 60');send('s3 120');await waitSettle();
const T=[0,2,5,3].map((i,k)=>arrive(i,[30,45,60,120][k],t0)/1000);
log('2) 4 khop cung luc: toi dich sau',T.map(x=>x.toFixed(2)).join(' / '),'s | chenh',(Math.max(...T)-Math.min(...T)).toFixed(2),'s');
chk(Math.max(...T)-Math.min(...T)<=0.1,'khong dong bo');

send('home');await waitSettle();
const kd=(c,k)=>dispatchEvent(new KeyboardEvent('keydown',{code:c,key:k})),ku=(c,k)=>dispatchEvent(new KeyboardEvent('keyup',{code:c,key:k}));
t0=now();kd('KeyA','a');kd('ArrowUp','ArrowUp');let lag=0;
for(let k=0;k<50;k++){await sleep(20);const s=last();lag=Math.max(lag,Math.abs(s.tt[0]-s.a[0]),Math.abs(s.tt[3]-s.a[3]))}
ku('KeyA','a');ku('ArrowUp','ArrowUp');const tr=now();await waitSettle();
const fin=last();
log(`3) Giu A + mui ten len 1 s: de ${fin.a[0]} (dich ${fin.tt[0]}), co tay ${fin.a[3]} (dich ${fin.tt[3]}) | tre toi da ${lag} do | khong vuot: ${H.filter(h=>h.t>=tr).every(h=>h.a[0]<=fin.tt[0]&&h.a[3]<=fin.tt[3])}`);
chk(fin.a[0]>130&&fin.a[3]>130,'phim khong chay dong thoi');chk(lag<=8,'tre lon');chk(mono(0,t0,1)&&mono(3,t0,1),'phim dao chieu');
chk(H.filter(h=>h.t>=tr).every(h=>h.a[0]<=fin.tt[0]&&h.a[3]<=fin.tt[3]),'vuot dich sau khi tha phim');
send('home');await waitSettle();t0=now();kd('KeyW','w');await sleep(200);ku('KeyW','w');await waitSettle();const mW=H.filter(h=>h.t>=t0&&h.msg).map(h=>h.msg)[0]||'';
const lim2=[C.servos[2].min,C.servos[2].max];send('cal 2 lim 15 165');await sleep(100);
send('s1 60');send('s2 130');send('s3 60');await waitSettle();
const pE=last().tt.slice(1,4).join();t0=now();kd('KeyE','e');await sleep(400);ku('KeyE','e');await waitSettle();
const p0=last().tt.slice(1,4).join();kd('KeyS','s');await sleep(400);ku('KeyS','s');await waitSettle();const p1=last().tt.slice(1,4).join();
kd('KeyW','w');kd('KeyQ','q');await sleep(400);ku('KeyW','w');ku('KeyQ','q');const cW=await waitSettle();const p2=last().tt.slice(1,4).join();
const okFollow=cW<=400;
log(`   O home bam W: "${mW}" \n   Tu tu the gap (vai/khuyu/co tay ${pE}): giu E 0.4 s -> ${p0} | giu S -> ${p1} | giu W+Q cung luc -> ${p2} | troi sau khi nha W+Q: ${Math.round(cW)} ms`);chk(/Ngoai tam voi/.test(mW)&&p0!=pE&&p1!=p0&&p2!=p1&&okFollow&&last().a.join()==last().tt.join(),'IK W/S/E');
send(`cal 2 lim ${lim2[0]} ${lim2[1]}`);await sleep(100);

send('home');await waitSettle();
send('rec_start');await sleep(500);send('s0 70');await sleep(500);send('s0 50');await sleep(500);send('s0 90');await sleep(300);send('rec_stop');
await sleep(50);const nrec=last().msg||'';log('4) Luu lo trinh:',H.filter(h=>h.msg).slice(-1)[0].msg);
await waitSettle();send('s0 30');await waitSettle();
t0=now();send('play');const pd=await waitSettle(10000);
const ch=[];let pv=30;for(const h of H){if(h.t<t0)continue;if(pv!==null&&h.tt[0]!=pv)ch.push({t:h.t,v:h.tt[0]});pv=h.tt[0]}
const a90=(H.find(h=>h.t>=t0&&h.a[0]==90&&h.play)||{t:NaN}).t-t0;const gaps=ch.slice(1).map((c,k)=>Math.round(c.t-ch[k].t));
log(`   Phat lai: ve diem dau sau ${(a90/1000).toFixed(2)} s, doi dich ${ch.map(c=>c.v).join(' -> ')}, khoang cach ${gaps.join(', ')} ms (luc luu 500, 500), xong sau ${(pd/1000).toFixed(2)} s, tin: ${H.filter(h=>h.msg&&h.t>=t0).map(h=>h.msg).join(' | ')}`);
chk(ch.map(c=>c.v).join()=='90,70,50,90','thu tu phat lai');chk(gaps.length==3&&gaps.slice(1).every(g=>Math.abs(g-500)<=60),'nhip phat lai');
chk(Math.abs(ch[1].t-ch[0].t-(967+500))<120,'cho ve diem dau');log(`   tu luc bam phat den lan doi dich thu 2: ${Math.round(ch[1].t-ch[0].t)} ms (ly thuyet 967 + 500)`);chk(H.some(h=>h.t>=t0&&h.msg=='Phat xong'),'khong bao phat xong');chk(last().a[0]==90&&!last().play,'ket thuc phat lai');

send('home');await waitSettle();send('rec_start');await sleep(100);send('s0 170');await sleep(100);send('rec_stop');await waitSettle();send('home');await waitSettle();
send('play');await sleep(700);const sb=last();send('play_stop');const ts=now();await sleep(60);const sp=last();await waitSettle();
log(`5) Dung phat giua chung: dang o ${sb.a[0]} -> diem dung ${sp.tt[0]} (dung tai ${last().a[0]}) | khong dao chieu: ${mono(0,ts-60,1)} | play=${last().play}`);
chk(sp.tt[0]>sb.a[0]&&sp.tt[0]-sb.a[0]<=25&&mono(0,ts-60,1)&&last().a[0]==sp.tt[0]&&!last().play,'dung phat lai');

send('home');await waitSettle();send('s0 170');await sleep(400);send('estop');await sleep(60);const e1=last();await sleep(500);const e2=last();
send('s0 10');await sleep(60);const m1=last().msg;send('home');await sleep(60);const e3=last();
log(`6) Dung khan cap khi de dang chay: giu tai ${e1.a[0]} (dich ${e1.tt[0]}), 0.5 s sau ${e2.a[0]} | lenh moi bi chan: "${m1}"`);
chk(e1.estop&&e1.a[0]==e1.tt[0]&&e2.a[0]==e1.a[0]&&e3.a[0]==e1.a[0]&&e3.tt[0]==e1.tt[0],'estop');chk(/Dang dung khan cap/.test(m1),'estop khong chan lenh');
send('resume');await sleep(500);const r1=last();
log(`   Tiep tuc: estop=${r1.estop}, de giu ${r1.a[0]} (dich ${r1.tt[0]})`);chk(!r1.estop&&r1.a[0]==e1.a[0]&&r1.tt[0]==e1.tt[0],'resume');
send('home');await waitSettle();chk(last().a[0]==90,'home sau resume');

log(fail.length?'KET QUA: LOI -> '+fail.join('; '):'KET QUA: TAT CA DAT');
const pre=document.createElement('pre');pre.id='out';pre.textContent=out.join('\n');document.body.appendChild(pre);
})();
</script>
