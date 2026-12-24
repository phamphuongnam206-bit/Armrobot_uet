<script>
(async()=>{
const out=[],fail=[];const log=(...a)=>out.push(a.join(' '));const chk=(c,s)=>{if(!c)fail.push(s)};
const sleep=ms=>new Promise(r=>setTimeout(r,ms));const now=()=>performance.now();
let H=[];const orig=ws.onmessage;
ws.onmessage=e=>{orig(e);const m=JSON.parse(e.data);if(m.a)H.push({t:now(),a:[...m.a],tt:[...m.t],u:[...m.u],ut:[...m.ut],co:m.co?[...m.co]:null,cd:m.cd,msg:m.msg})};
const last=()=>H[H.length-1];
const waitSettle=async(max=8000)=>{const t0=now();while(now()-t0<max){await sleep(20);const s=last();if(s&&s.t>t0+5&&s.u.every((v,i)=>v==s.ut[i]))return now()-t0}return -1};
const waitCo=async(max=3000)=>{await sleep(60);const t0=now();let p=JSON.stringify(last().co),n=0;while(now()-t0<max){await sleep(40);const c=JSON.stringify(last().co);if(c==p){if(++n>=4)return}else{n=0;p=c}}};
const msgs=t0=>H.filter(h=>h.t>=t0&&h.msg).map(h=>h.msg);
const put=(id,v)=>{const e=$(id);e.value=v;e.dispatchEvent(new Event('input'));e.dispatchEvent(new Event('change'))};
const near=(a,b,t)=>Math.abs(a-b)<=t;
const K=[4,2.5,1.5];
const measure=()=>{const s=last(),o=s.a.map((v,i)=>v+s.co[i]);let p=[...o];
 for(let it=0;it<40;it++){const g=gravN(C,p);for(let k=0;k<3;k++)p[k+1]=o[k+1]-K[k]*g[k]/C.dir[k]}
 return incl(C,p)};
const RUN=location.hash=='#3'?3:location.hash=='#2'?2:1;
await sleep(300);
if(RUN==1){
 log('A) Giao dien Bo bu');
 tab('H');await sleep(50);
 chk($('calW').rows.length==4&&$('calL').rows.length==7,'thieu dong bang');
 chk($('bOn').checked&&C.comp.on==1,'mac dinh phai bat');
 chk(last().co&&last().co.every(v=>v==0),'mac dinh bu phai = 0');
 log(`   bang trong luc ${$('calW').rows.length-1} dong, bang tung servo ${$('calL').rows.length-1} dong, dang bu: ${last().co.join(' ')}`);
 send('home');await waitSettle();await sleep(100);
 chk($('wa0').textContent=='90.0°'&&$('wa1').textContent=='90.0°','khau nghieng theo lenh o home phai 90');

 log('B) Bu 45/135 do (khuyu)');
 send('cal 2 pul 500 2400');send('cal 2 lim 15 165');await sleep(100);
 put('la2',4);put('lb2',-2);await sleep(100);
 chk(C.comp.lin[2][0]==4&&C.comp.lin[2][1]==-2&&last().cd==1,'lin khong ap dung');
 const r={};
 for(const a of[45,135,90,60]){send('s2 '+a);await waitSettle();await waitCo();r[a]=last().co[2]}
 log(`   khuyu 45 -> ${r[45]}, 135 -> ${r[135]}, 90 -> ${r[90]}, 60 -> ${r[60]} | o "Dang bu": ${$('lo2').textContent}`);
 chk(r[45]==4&&r[135]==-2&&r[90]==0&&near(r[60],2.7,0.05),'gia tri bu phi tuyen sai');

 log('C) Doi thong so thi bu doi tu tu');
 send('s2 45');await waitSettle();await waitCo();
 const t0=now();put('la2',14);await sleep(500);
 const seq=H.filter(h=>h.t>=t0).map(h=>({t:h.t,v:h.co[2]}));let mr=0;
 for(let k=1;k<seq.length;k++){const dt=(seq[k].t-seq[k-1].t)/1000;if(dt>0)mr=Math.max(mr,(seq[k].v-seq[k-1].v)/dt)}
 const t10=seq.find(x=>x.v>=14);
 log(`   4 -> 14 do: toi 14 sau ${t10?Math.round(t10.t-t0):'-'} ms, toc do doi lon nhat ${mr.toFixed(0)} do/s (gioi han 60)`);
 log(`   lan cap nhat dau tien sau khi doi: ${seq[0].v} do (khong nhay thang len 14)`);
 chk(t10&&t10.t-t0>=150&&seq[0].v<8,'bu nhay qua nhanh');
 put('la2',0);put('lb2',0);await waitCo();

 log('D) Khe ho (xoay de)');
 put('lg0',2);await sleep(60);
 send('s0 120');await waitSettle();await waitCo();const up=last().co[0];
 send('s0 60');await waitSettle();await waitCo();const dn=last().co[0];
 log(`   khe ho 2 do: di len -> ${up}, di xuong -> ${dn}`);
 chk(up==1&&dn==-1,'khe ho sai');
 put('lg0',0);send('s0 90');await waitSettle();await waitCo();

 log('E) Do va tinh bu trong luc (tay gia lap vong 4 / 2.5 / 1.5 do)');
 $('bPose').click();await waitSettle();await waitCo();
 const s=last();log(`   tu the do: vai ${s.a[1]}, khuyu ${s.a[2]}, co tay ${s.a[3]} | theo lenh ${$('wa0').textContent} ${$('wa1').textContent} ${$('wa2').textContent}`);
 chk(s.a[1]==30&&s.a[2]==60&&s.a[3]==90,'tu the do sai');
 let m=measure();log(`   lan 1 do duoc: ${m.map(v=>v.toFixed(2)).join(' / ')}`);
 m.forEach((v,k)=>put('wm'+k,v.toFixed(2)));
 $('bFit').click();await sleep(150);await waitCo();
 log(`   -> vong ${C.comp.sag.map(v=>(+v).toFixed(2)).join(' / ')} | ${$('fitSt').textContent}`);
 chk(C.comp.sag.every((v,k)=>near(v,K[k],0.1)),'tinh bu lan 1 sai');
 chk([0,1,2].every(k=>$('wm'+k).value===''),'chua xoa o do');
 m=measure();log(`   lan 2 do duoc: ${m.map(v=>v.toFixed(2)).join(' / ')} | dang bu vai/khuyu/co tay ${last().co.slice(1,4).join(' / ')}`);
 chk(near(m[0],30,0.3)&&near(m[1],0,0.3)&&near(m[2],0,0.3),'sau khi bu van lech');
 m.forEach((v,k)=>put('wm'+k,v.toFixed(2)));$('bFit').click();await sleep(150);await waitCo();
 log(`   -> chinh lai ${C.comp.sag.map(v=>(+v).toFixed(2)).join(' / ')}`);
 chk(C.comp.sag.every((v,k)=>near(v,K[k],0.08)),'tinh bu lan 2 sai');

 log('F) Chan sai');
 let t1=now();put('ws0',30);await sleep(120);
 chk(near(C.comp.sag[0],K[0],0.08)&&near(+$('ws0').value,C.comp.sag[0],0.01)&&msgs(t1).some(x=>x.includes('khong hop le')),'phai chan vong 30');
 t1=now();put('lg1',-1);await sleep(120);chk(C.comp.gap[1]==0&&msgs(t1).some(x=>x.includes('khong hop le')),'phai chan khe ho am');
 put('wm0',10);put('wm1','');$('bFit').click();await sleep(50);
 const w1=$('fitSt').textContent;
 send('home');await waitSettle();[0,1,2].forEach(k=>put('wm'+k,5));$('bFit').click();await sleep(50);
 const w2=$('fitSt').textContent;
 log(`   vong 30 -> bi chan | thieu o do -> "${w1}" | o home -> "${w2.slice(0,45)}..."`);
 chk(w1.includes('Nhập đủ')&&w2.includes('thẳng đứng'),'canh bao do sai');
 [0,1,2].forEach(k=>put('wm'+k,''));

 log('G) Tat / bat bo bu');
 $('bPose').click();await waitSettle();await waitCo();const onCo=last().co.slice(1,4);
 $('bOn').checked=false;$('bOn').dispatchEvent(new Event('change'));await waitCo();const offCo=last().co.slice(1,4);
 $('bOn').checked=true;$('bOn').dispatchEvent(new Event('change'));await waitCo();const backCo=last().co.slice(1,4);
 log(`   bat ${onCo.join('/')} -> tat ${offCo.join('/')} -> bat lai ${backCo.join('/')}`);
 chk(offCo.every(v=>v==0)&&JSON.stringify(onCo)==JSON.stringify(backCo)&&onCo[0]>3,'tat/bat sai');

 log('H) Luu / so goc / doc lai');
 put('lb3',1.5);put('lg4',0.5);await sleep(60);
 $('bSave').click();await sleep(100);
 const saved=JSON.parse(localStorage.getItem('robotarm_cal'));
 chk(saved.cmp&&near(saved.cmp.sag[0],K[0],0.08)&&saved.cmp.lin[3][1]==1.5&&saved.cmp.gap[4]==0.5,'luu thieu bo bu');
 send('cal_default');await sleep(120);const d0=C.comp.sag.every(v=>v==0)&&C.comp.lin[3][1]==0;
 send('cal_load');await sleep(120);const l0=near(C.comp.sag[0],K[0],0.08)&&C.comp.lin[3][1]==1.5;
 log(`   so goc: bu ve 0 = ${d0} | doc lai: ${l0} | o nhap vong vai = ${$('ws0').value}`);
 chk(d0&&l0&&near(+$('ws0').value,K[0],0.08),'so goc / doc lai sai');
 await waitCo();
}else if(RUN==2){
 tab('H');await sleep(50);
 log(`I) Mo lai trang: vong ${C.comp.sag.map(v=>(+v).toFixed(2)).join('/')}, bu 135 co tay ${C.comp.lin[3][1]}, khe ho xoay co tay ${C.comp.gap[4]}, bat=${C.comp.on}`);
 chk(C.comp.sag.every((v,k)=>near(v,K[k],0.08))&&C.comp.lin[3][1]==1.5&&C.comp.gap[4]==0.5&&$('bOn').checked,'mat bo bu sau khi mo lai');
 chk(near(+$('ws1').value,K[1],0.08)&&+$('lb3').value==1.5,'o nhap khong hien so da luu');
 $('bPose').click();await waitSettle();await waitCo();const m=measure();
 log(`   do lai sau khi mo: ${m.map(v=>v.toFixed(2)).join(' / ')} (lenh 30 / 0 / 0)`);
 chk(near(m[0],30,0.3)&&near(m[1],0,0.3)&&near(m[2],0,0.3),'bu sau khi mo lai sai');
 const b=JSON.parse(localStorage.getItem('robotarm_cal'));delete b.cmp;b.floor=33;localStorage.setItem('robotarm_cal',JSON.stringify(b));
}else{
 log(`J) Ban luu cu (chua co bo bu): mat ban ${C.floor} mm, vong ${C.comp.sag.join('/')}, bat=${C.comp.on}`);
 chk(C.floor==33&&C.comp.sag.every(v=>v==0)&&C.comp.on==1,'doc ban luu cu sai');
}
log(fail.length?'KET QUA: LOI -> '+fail.join('; '):'KET QUA: TAT CA DAT');
const pre=document.createElement('pre');pre.id='out';pre.textContent=out.join('\n');document.body.appendChild(pre);
})();
</script>
