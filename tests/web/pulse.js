<script>
(async()=>{
const out=[],fail=[];const log=(...a)=>out.push(a.join(' '));const chk=(c,s)=>{if(!c)fail.push(s)};
const sleep=ms=>new Promise(r=>setTimeout(r,ms));const now=()=>performance.now();
let H=[],TX=[];const orig=ws.onmessage,sd=ws.send;
ws.onmessage=e=>{orig(e);const m=JSON.parse(e.data);if(m.u)H.push({t:now(),u:[...m.u],ut:[...m.ut],n:m.n,msg:m.msg})};
ws.send=m=>{TX.push(m);sd(m)};
const last=()=>H[H.length-1];
const waitSettle=async(max=8000)=>{const t0=now();while(now()-t0<max){await sleep(20);const s=last();if(s&&s.t>t0+5&&s.u.every((v,i)=>v==s.ut[i]))return now()-t0}return -1};
const msgs=t0=>H.filter(h=>h.t>=t0&&h.msg).map(h=>h.msg);
const put=(id,v)=>{const e=$(id);e.value=v;e.dispatchEvent(new Event('input'));e.dispatchEvent(new Event('change'))};
const drag=(id,v)=>{const e=$(id);e.value=v;e.dispatchEvent(new Event('input'))};
const key=(t,c,k,el)=>(el||window).dispatchEvent(new KeyboardEvent(t,{code:c,key:k,bubbles:true}));
const btn=(ch,k)=>$('n'+ch).parentElement.querySelectorAll('button')[k>0?1:0].click();
const RUN=location.hash=='#2'?2:1;
await sleep(400);
if(RUN==1){
 log('A) Moi khop hien xung va so do tu tinh');
 send('home');await waitSettle();
 const want=['1665 µs = 90°','1730 µs = 90°','1498 µs = 90°','1450 µs = 90°','1700 µs = 90°','1292 µs = 75°'];
 log('   '+want.map((_,i)=>$('v'+i).textContent).join(' | '));
 chk(want.every((w,i)=>$('v'+i).textContent==w)&&[1665,1730,1498,1450,1700,1292].every((v,i)=>+$('n'+i).value==v),'chu hien o tu the mac dinh');
 chk(+$('r1').min==550&&+$('r1').max==1730&&+$('r2').min==400&&+$('r2').max==1900&&+$('r5').min==817&&+$('r5').max==1767,'thanh truot phai theo xung');
 chk(+$('stp').value==30,'buoc mac dinh 30 us');

 log('B) Go so xung');
 put('n4',400);await waitSettle();const a1=$('v4').textContent;put('n4',2800);await waitSettle();const a2=$('v4').textContent;
 put('n4',9999);await waitSettle();const a3=$('n4').value;put('n4',50);await waitSettle();const a4=$('n4').value;put('n4','');await sleep(60);const a5=$('n4').value;
 put('n4',1777);await waitSettle();
 log(`   xoay co tay: go 400 -> "${a1}", 2800 -> "${a2}", 9999 -> ${a3}, 50 -> ${a4}, bo trong -> ${a5}, 1777 -> "${$('v4').textContent}"`);
 chk(a1=='400 µs = -7.5°'&&a2=='2800 µs = 172.5°'&&a3=='2800'&&a4=='400'&&a5=='400'&&$('v4').textContent=='1777 µs = 95.8°','o go xung');
 put('n2',1900);await waitSettle();log(`   khuyu 1900 -> "${$('v2').textContent}"`);chk($('v2').textContent=='1900 µs = 123°','khuyu 1900');
 put('n0',2000);await sleep(150);const mv=$('v0').classList.contains('mv'),mid=last().u[0];$('n0').focus();$('n0').value='18';$('n0').dispatchEvent(new Event('input'));await sleep(200);
 const typing=$('n0').value;await waitSettle();const kept=$('n0').value;$('n0').value='1800';$('n0').dispatchEvent(new Event('input'));$('n0').dispatchEvent(new Event('change'));$('n0').blur();await waitSettle();
 log(`   dang chay (${mid} us, chu vang=${mv}) thi go "18": o van la "${typing}", tay dung han van la "${kept}", go xong 1800 -> "${$('v0').textContent}"`);
 chk(mv&&typing=='18'&&kept=='18'&&last().u[0]==1800,'dang go ma o bi ghi de');
 send('home');await waitSettle();

 log('C) Nut - / + va o Buoc');
 btn(4,1);await waitSettle();const b1=last().u[4];btn(4,-1);btn(4,-1);await waitSettle();const b2=last().u[4];
 put('stp',7);TX=[];for(let k=0;k<10;k++)btn(4,1);await sleep(80);await waitSettle();const b3=last().u[4],nTx=TX.length,end=TX[TX.length-1];
 put('stp',900);const b4=$('stp').value;put('stp',0);const b5=$('stp').value;put('stp',5);
 log(`   buoc 30: + -> ${b1}, - - -> ${b2} | buoc 7: nhan nhanh 10 lan + -> ${b3} (gui ${nTx} lenh) | buoc 900 -> ${b4}, 0 -> ${b5}`);
 chk(b1==1730&&b2==1670&&b3==1740&&end=='u4 1740'&&b4=='500'&&b5=='30','nut - +: '+[b1,b2,b3,b4,b5,end]);
 chk(localStorage.getItem('robotarm_step')=='5','buoc phai duoc nho');
 btn(0,1);await waitSettle();chk(last().u[0]==1670,'de + 5 us');btn(0,-1);await waitSettle();

 log('D) Thanh truot va nut xoay');
 TX=[];for(let v=1290;v<=1700;v+=5){drag('r5',v);await sleep(4)}drag('r5',1700);await waitSettle();
 log(`   keo kep toi 1700: den ${last().u[5]}, gui ${TX.length} lenh, lenh cuoi "${TX[TX.length-1]}"`);
 chk(last().u[5]==1700&&TX.length<60&&TX[TX.length-1]=='u5 1700','thanh truot');
 const sv=$('kh0').closest('svg'),bx=sv.getBoundingClientRect(),at=(x,y)=>({clientX:bx.left+x*bx.width/170,clientY:bx.top+y*bx.height/110,pointerId:1,bubbles:true});
 sv.setPointerCapture=()=>{};const hit=async(x,y)=>{sv.onpointerdown(at(x,y));sv.onpointerup();await waitSettle();return last().u[0]};
 const k1=await hit(15,95),k2=await hit(155,95),k3=await hit(85,25);
 log(`   nut xoay de: ben trai ${k1}, ben phai ${k2}, tren cung ${k3} us`);
 chk(k1==400&&k2==2789&&k3==Math.round(2789-(2789-400)/2),'nut xoay');
 const pos=$('kh0');chk(Math.abs(pos.getAttribute('cx')-85)<0.6&&Math.abs(pos.getAttribute('cy')-25)<0.6,'cham tron phai nam tren cung');

 log('E) Ban phim');
 send('home');await waitSettle();put('stp',12);
 const tap=async(c,k)=>{const f=[...last().ut];key('keydown',c,k);await sleep(60);key('keyup',c,k);await waitSettle();return last().ut.map((v,i)=>v-f[i])};
 const T={KeyA:'a',KeyD:'d',ArrowUp:'ArrowUp',ArrowDown:'ArrowDown',ArrowLeft:'ArrowLeft',ArrowRight:'ArrowRight',KeyR:'r',KeyT:'t'},d={};
 for(const c in T)d[c]=(await tap(c,T[c])).join(',');
 log('   nhan 1 lan (buoc 12): '+Object.entries(d).map(([c,v])=>`${c} ${v}`).join(' | '));
 chk(d.KeyA=='-12,0,0,0,0,0'&&d.KeyD=='12,0,0,0,0,0'&&d.ArrowUp=='0,0,0,12,0,0'&&d.ArrowDown=='0,0,0,-12,0,0'&&d.ArrowLeft=='0,0,0,0,0,-12'&&d.ArrowRight=='0,0,0,0,0,12'&&d.KeyR=='0,0,0,0,-12,0'&&d.KeyT=='0,0,0,0,12,0','phim 1 lan phai di dung 1 buoc');
 put('stp',30);const t0=now();key('keydown','KeyT','t');await sleep(1000);key('keyup','KeyT','t');const e0=last().ut[4],p0=last().u[4];await waitSettle();
 log(`   giu T 1 s (buoc 30): 1700 -> ${last().u[4]} us, luc nha phim tay o ${p0}, dich ${e0}`);
 chk(last().u[4]>=2150&&last().u[4]<=2390&&last().u[4]-p0<=130,'giu phim');
 const f4=last().ut[4];const inp=$('n1');inp.focus();key('keydown','KeyT','t',inp);await sleep(100);key('keyup','KeyT','t',inp);inp.blur();await sleep(100);
 chk(last().ut[4]==f4,'dang go so thi phim khong duoc chay tay');

 log('E2) Mat ban: tu dieu khien thi khong chan');
 send('home');await waitSettle();
 const low=()=>{const D=Math.PI/180,a=S.t,J=k=>C.dir[k]*(a[k+1]-C.zero[k])*D,t1=J(0),t2=t1+J(1),t3=t2+J(2),z=C.L[0]+C.L[1]*Math.sin(t1)+C.L[2]*Math.sin(t2);return Math.min(z,z+C.tip*Math.sin(t3))};
 const g0=[C.guard,$('gG').value],g1=now();put('n2',820);await waitSettle();put('n1',550);await waitSettle();const z1=low(),r1=last().ut[1],c1=msgs(g1).some(x=>/^Chan/.test(x));
 send('home');await waitSettle();put('gG',1);await sleep(100);const g2=now();put('n2',820);await waitSettle();put('n1',550);await waitSettle();const r2=last().ut[1],c2=msgs(g2).some(x=>/^Chan/.test(x)),bx1=$('n1').value;
 log(`   mac dinh "${$('gG').options[g0[1]].textContent}": vai ve ${r1} us, dau kep ${z1.toFixed(0)} mm so voi mat ban, bi chan=${c1} | bat chan: vai o ${r2} us, bi chan=${c2}, o xung ve ${bx1}`);
 chk(g0.join()=='0,0'&&r1==550&&z1<0&&!c1&&r2==1730&&c2&&bx1=='1730','bo chan mat ban');
 put('gG',0);await sleep(100);chk(C.guard==0,'tat chan');send('home');await waitSettle();
 key('keydown','KeyT','t');await sleep(300);key('keyup','KeyT','t');await waitSettle();const f5=last().ut[4];

 log('F) Dung khan cap / phat lai thi khoa');
 send('estop');await sleep(80);TX=[];btn(4,1);put('n4',900);drag('r5',900);await sleep(120);
 chk(!TX.length&&last().ut[4]==f5&&+$('n4').value==f5,'dung khan cap ma van gui lenh: '+TX.join());send('resume');await sleep(80);
 send('home');await waitSettle();

 log('G) Hieu chinh theo xung');
 tab('H');await sleep(50);
 const deg=id=>$(id).textContent;
 log(`   xoay co tay: min ${$('cn4').value} (${deg('cnd4')}), max ${$('cx4').value} (${deg('cxd4')}), mac dinh ${$('ch4').value} (${deg('chd4')}), park ${$('cq4').value} (${deg('cqd4')}), toc do ${$('cs4').value} us/s (${deg('csd4')}), gia toc ${$('ca4').value} (${deg('cad4')})`);
 chk($('cn4').value=='400'&&deg('cnd4')=='-7.5°'&&$('cx4').value=='2800'&&deg('cxd4')=='172.5°'&&$('ch4').value=='1700'&&deg('chd4')=='90°'&&$('cs4').value=='2000'&&deg('csd4')=='150°/s','bang hieu chinh');
 chk($('cq1').value=='1500'&&$('cq2').value=='820'&&$('cx2').value=='1900','park / max theo so Nam do');
 put('cq2',850);await sleep(100);chk(C.servos[2].pu==850&&TX[TX.length-1]=='calu 2 park 850','park: '+TX[TX.length-1]);
 const u0=[...last().u];const keep=['cn','cx','ch','cq','cs','ca'].map(k=>$(k+'4').value).join();
 put('cr4',2600);await sleep(150);
 log(`   doi dai 180 do cua xoay co tay 2400 -> 2600: xung dang giu ${u0[4]} -> ${last().u[4]}, o min "${deg('cnd4')}", max "${deg('cxd4')}", cac so us khong doi=${keep==['cn','cx','ch','cq','cs','ca'].map(k=>$(k+'4').value).join()}`);
 chk(last().u.join()==u0.join()&&last().ut.join()==u0.join()&&deg('cnd4')=='0°'&&deg('cxd4')=='166.2°'&&keep==['cn','cx','ch','cq','cs','ca'].map(k=>$(k+'4').value).join(),'doi dai lam servo chay hoac doi so us');
 put('cr4',2400);await sleep(150);put('cc4',1760);await sleep(150);chk(last().u[4]==u0[4]&&deg('chd4')=='85.5°','doi tam 90: '+deg('chd4'));
 put('cr3',-1900);await sleep(150);const z3=$('gz2').value,g3=$('gd2').value;
 log(`   dao chieu gap co tay: dai ${$('cr3').value}, xung giu ${last().u[3]}, xung 0 cua khau ${z3}, chieu ${g3}`);
 chk(last().u[3]==u0[3]&&z3=='1450'&&g3=='1'&&C.dir[2]==-1&&C.servos[3].lo==606&&C.servos[3].hi==2294,'dao chieu dai xung');
 const inc=incl(C,S.a).map(v=>v.toFixed(1)).join();put('cr3',1900);await sleep(150);chk(incl(C,S.a).map(v=>v.toFixed(1)).join()==inc,'dao chieu thi mo hinh khong duoc doi');
 let t1=now();put('cn4',300);await sleep(120);chk(+$('cn4').value==400&&msgs(t1).some(x=>/khong hop le/.test(x)),'min 300 phai bi tu choi');
 send('cal_default');await sleep(120);
 put('gz1',1880);await sleep(120);log(`   xung khi cang tay thang hang 1880 -> ${(+C.zero[1]).toFixed(3)} do, o hien "${deg('gk1')}"`);
 chk(Math.abs(C.zero[1]-121.367)<0.002&&$('gz1').value=='1880'&&deg('gk1')=='= 121.4°','diem 0 cua khau');
 send('cal_default');await sleep(100);

 log('H) Chuan bi ban luu kieu cu (theo do)');
 const b={s:C.servos.map(s=>[s.pmin,s.pmax,Math.max(0,Math.round(s.min)),Math.round(s.max),Math.round(s.home),60,200,Math.round(s.home)]),osc:25e6,zero:[0,123,90],dir:[1,1,1],floor:12,calm:1};
 b.s[4][7]=100;b.s[3][7]=80;localStorage.setItem('robotarm_cal',JSON.stringify(b));
 localStorage.setItem('robotarm_path',JSON.stringify([{a:[90,90,90,80,100,75],dt:0},{a:[70,90,90,80,100,75],dt:300},{a:[110,90,90,80,120,60],dt:300}]));
}else{
 log('I) Mo lai voi ban luu kieu cu');
 log(`   khoi dong o ${last().u.join('/')} us, lo trinh ${last().n} diem, mat ban ${C.floor}, buoc ${$('stp').value}`);
 chk(last().u[4]==1833&&last().u[3]==1344&&C.floor==12&&last().n==3&&C.servos[4].lo==500,'doc ban luu cu');
 chk($('stp').value=='30','buoc da nho');
 send('play');await sleep(100);const t0=now();while(now()-t0<9000&&!msgs(t0).includes('Phat xong'))await sleep(50);await waitSettle();
 log(`   phat lai lo trinh cu: ket thuc o ${last().u.join('/')} us`);
 chk(last().u[0]==Math.round(2930-2530*110/180)&&last().u[4]==2100&&last().u[5]==1133,'phat lai lo trinh cu');
 send('cal_save');send('path_save');await sleep(400);const c=JSON.parse(localStorage.getItem('robotarm_cal')),p=JSON.parse(localStorage.getItem('robotarm_path'));
 chk(c.u&&c.u.length==6&&!c.s&&c.u[4][7]==1833&&p[2].u[4]==2100,'luu lai phai theo xung');
}
log(fail.length?'KET QUA: LOI -> '+fail.join('; '):'KET QUA: TAT CA DAT');
const pre=document.createElement('pre');pre.id='out';pre.textContent=out.join('\n');document.body.appendChild(pre);
})();
</script>
