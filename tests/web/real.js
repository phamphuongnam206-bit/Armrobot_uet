<script>
(async()=>{
const out=[],fail=[];const log=(...a)=>out.push(a.join(' '));const chk=(c,s)=>{if(!c)fail.push(s)};
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
const until=async(f,max=8000)=>{const t0=Date.now();while(Date.now()-t0<max){if(f())return Date.now()-t0;await sleep(20)}return -1};
const mock=async u=>(await fetch('/mock/'+u)).json();
const st=()=>$('uSt').textContent;
const finish=async()=>{log(fail.length?'KET QUA: LOI -> '+fail.join('; '):'KET QUA: TAT CA DAT');await fetch('/mock/result',{method:'POST',body:out.join('\n')})};
const kept=sessionStorage.getItem('t_out');
if(kept){
 sessionStorage.removeItem('t_out');const [o,f]=JSON.parse(kept);out.push(...o);fail.push(...f);
 const t=await until(()=>C&&$('conn').textContent=='Đã kết nối'&&$('v0').textContent!='');
 log(`   trang tu tai lai sau khi nap: tab Cap nhat mo=${!$('pageU').hidden}, bao "${st()}", build "${$('uBuild').textContent}", ket noi lai sau ${t} ms`);
 chk(t>=0&&!$('pageU').hidden&&st()=='Đã chạy bản mới (build B).'&&$('uBuild').textContent=='B'&&sessionStorage.getItem('robotarm_new')===null,'trang tai lai sau khi nap');
 return finish();
}
const trueReload=reload;let nReload=0;reload=()=>{nReload++};
try{
 log('A) Ket noi (server gia ESP32, trang that - khong phai mo phong)');
 let t=await until(()=>$('conn').textContent=='Đã kết nối'&&/sóng/.test($('wifi').textContent));
 log(`   dau trang: "${$('conn').textContent}" | "${$('wifi').textContent}" | bang mat ket noi an=${$('lost').hidden}`);
 chk(t>=0&&$('wifi').textContent=='WiFi RobotArm · sóng -58 dBm (trung bình) · 1 thiết bị'&&$('lost').hidden,'dau trang khi ket noi');
 await sleep(2500);
 let r=await mock('rx');const hb=r.rx.filter(x=>x[1]=='hb'&&x[0]>r.now-2000).map(x=>x[0]);
 const g=hb.slice(1).map((v,i)=>v-hb[i]),avg=g.reduce((a,b)=>a+b,0)/(g.length||1);
 log(`   'hb' trong 2 s cuoi: ${hb.length} lan, cach trung binh ${avg.toFixed(0)} ms, lon nhat ${Math.max(...g)} ms`);
 chk(hb.length>=5&&avg>=250&&avg<=350&&Math.max(...g)<600,'nhip hb');

 log('A2) Chong rung de');
 const NHA='Đế đang nhả lực (chống rung)',has=()=>$('status').textContent.includes(NHA);
 const b0=has();await fetch('/mock/be?v=0');const t1=await until(has,2000);await fetch('/mock/be?v=1');const t2=await until(()=>!has(),2000);
 const g0=$('gC').value;$('gC').value='2';$('gC').dispatchEvent(new Event('change'));await sleep(200);
 r=await mock('rx');const cc=r.rx.filter(x=>x[1].startsWith('calg calm')).map(x=>x[1]);
 log(`   muc luc dau ${g0}, chon 2 -> trang gui "${cc.join(' | ')}"; dong "${NHA}": truoc=${b0}, khi ESP32 bao nha hien sau ${t1} ms, giu lai thi mat sau ${t2} ms`);
 chk(g0=='1'&&cc.join('|')=='calg calm 2'&&!b0&&t1>=0&&t2>=0,'chong rung de tren trang that');

 log('A3) Trang that gui lenh theo xung');
 const tx=async(re,f)=>{const n=(await mock('rx')).rx.length;await f();await sleep(250);return (await mock('rx')).rx.slice(n).map(x=>x[1]).filter(m=>re.test(m))};
 const fire=(id,v)=>{const e=$(id);e.value=v;e.dispatchEvent(new Event('input'));e.dispatchEvent(new Event('change'))};
 const press=async(c,k,ms)=>{dispatchEvent(new KeyboardEvent('keydown',{code:c,key:k}));await sleep(ms);dispatchEvent(new KeyboardEvent('keyup',{code:c,key:k}))};
 const u1=await tx(/^u/,()=>fire('n4',1777)),u2=await tx(/^u/,()=>$('n1').parentElement.querySelectorAll('button')[0].click()),u3=await tx(/^mu/,()=>press('KeyT','t',60)),u4=await tx(/^mu/,()=>press('KeyA','a',600)),u5=await tx(/^mu/,()=>press('KeyW','w',60));
 log(`   go 1777 -> "${u1.join()}" | nut - cua vai -> "${u2.join()}" | nhan T -> "${u3.join()}" | giu A 0,6 s -> ${u4.length} lan "${u4[0]}" | nhan W -> "${u5[0]}" x${u5.length}`);
 log(`   chu duoi khop: ${[0,1,2,3,4,5].map(i=>$('v'+i).textContent).join(' | ')}`);
 chk(u1.join()=='u4 1777'&&u2.join()=='u1 1700'&&u3.join()=='mu 0 0 30 0 0 0'&&u4.length>=8&&u4.length<=13&&u4.every(m=>m=='mu -30 0 0 0 0 0')&&u5[0]=='mu 0 0 0 0 5 0','lenh xung tren trang that');
 const gd=await tx(/^calg guard/,()=>fire('gG',1));log(`   chon chan mat ban -> "${gd.join()}"`);chk(gd.join()=='calg guard 1','nut chan mat ban');
 chk($('v0').textContent=='1665 µs = 90°'&&$('v4').textContent=='1700 µs = 90°','so do tren trang that');

 log('B) ESP32 im lang 4 s (mat song)');
 await fetch('/mock/silence?ms=4000');const t0=Date.now();
 let gap=-1;t=await until(()=>{if($('lost').hidden)return false;gap=Date.now()-lastRx;return true},6000);
 log(`   bang "Mat ket noi" hien ${gap} ms sau tin cuoi nhan duoc (${t} ms sau luc mat song); dau trang "${$('conn').textContent}" | "${$('wifi').textContent}"`);
 chk(t>=0&&gap>=2500&&gap<=2850&&$('conn').textContent=='Mất kết nối'&&$('wifi').textContent=='WiFi RobotArm','phat hien mat ket noi');
 t=await until(()=>$('lost').hidden&&$('conn').textContent=='Đã kết nối',10000);
 log(`   song tro lai: trang tu ket noi lai, ${Date.now()-t0} ms ke tu luc mat song`);
 chk(t>=0,'khong tu ket noi lai');

 log('C) Nap OTA');
 tab('U');await sleep(50);
 log(`   build "${$('uBuild').textContent}", firmware dang chay ${$('uSize').textContent}, cho trong ${$('uFree').textContent}`);
 log(`   chip "${$('uChip').textContent}", file build lay o "${$('uPath').textContent}"`);
 chk($('uBuild').textContent=='A'&&$('uSize').textContent=='960 KB'&&$('uFree').textContent=='1.280 KB','thong tin OTA');
 chk($('uChip').textContent=='ESP32-S3'&&$('uPath').textContent=='firmware/.pio/build/esp32s3/firmware.bin','chip va duong dan file');
 const setFile=b=>{const d=new DataTransfer();d.items.add(new File([b],'firmware.bin'));$('uFile').files=d.files};
 const tryGo=async pw=>{$('uPw').value=pw;await otaGo();return st()};
 let s=await tryGo('2712');log(`   chua chon file: "${s}"`);chk(s=='Chọn file firmware.bin trước.','chua chon file');
 setFile(new Uint8Array([0x50,0x4b,3,4,0,0]));s=await tryGo('2712');log(`   file zip: "${s}"`);chk(s.startsWith('File không phải firmware ESP32.'),'file sai');
 const big=new Uint8Array(1400*1024);big[0]=0xE9;setFile(big);s=await tryGo('2712');log(`   file 1,4 MB: "${s}"`);chk(/lớn hơn chỗ trống 1\.280 KB/.test(s),'file qua lon');
 const img=new Uint8Array(960*1024);for(let i=0;i<img.length;i++)img[i]=(i*2654435761>>>13)&255;img[0]=0xE9;img[12]=9;img[13]=0;
 const cu=img.slice();cu[12]=0;setFile(cu);s=await tryGo('2712');log(`   file cua ESP32 thuong: "${s}"`);
 chk(s=='File này build cho ESP32 thường, board đang chạy là ESP32-S3. Chọn đúng file của ESP32-S3.','file sai chip');
 setFile(img);
 s=await tryGo('');log(`   khong nhap mat khau: "${s}"`);chk(s=='Nhập mật khẩu nạp.','khong mat khau');
 s=await tryGo('1111');log(`   sai mat khau: "${s}"`);chk(s=='Sai mật khẩu nạp (còn 4 lần thử).','sai mat khau');
 await fetch('/mock/moving?v=1');s=await tryGo('2712');await fetch('/mock/moving?v=0');
 log(`   tay dang chay: "${s}"`);chk(s.startsWith('Tay đang chạy'),'409 dang chay');
 const seq=[],bars=new Set(),bt=[];let pb=-1;let busy=0,lost=0,lockGo=0;const tu=Date.now();
 await tryGo('2712');
 t=await until(()=>{const x=st().replace(/^Đang gửi file \d+%.*/,'Đang gửi file N%');if(seq[seq.length-1]!==x)seq.push(x);bars.add($('uBar').value);if($('uBar').value!=pb){pb=$('uBar').value;bt.push([Date.now()-tu,pb,st().slice(0,22)])}
  if(/ĐANG NẠP FIRMWARE/.test($('status').textContent)&&$('bHome').disabled&&$('bPark').disabled&&$('bRec').disabled)busy=1;
  if($('uGo').disabled)lockGo=1;if(!$('lost').hidden)lost=1;
  return /^(Đã chạy bản mới|ESP32 đã khởi động lại)/.test(st())},20000);
 log(`   bam Nap voi mat khau dung (${img.length} byte): ${seq.join(' -> ')}`);
 log(`   thanh tien trinh qua ${bars.size} muc (${Math.min(...bars)}..${Math.max(...bars)}%), khoa dieu khien khi nap=${busy}, khoa nut Nap=${lockGo}, bao mat ket noi luc khoi dong lai=${lost}, het ${Date.now()-tu} ms`);
 const r0=await mock('rx');log(`   moc thanh tien trinh [ms, %, chu]: ${JSON.stringify(bt)}`);
 r=await mock('rx');const h=new Uint8Array(await crypto.subtle.digest('SHA-1',img)),hex=[...h].map(x=>x.toString(16).padStart(2,'0')).join('');
 log(`   server nhan ${r.got&&r.got.len} byte, SHA-1 ${r.got&&r.got.sha1==hex?'khop':'KHONG khop'}; build tren trang: "${$('uBuild').textContent}"`);
 chk(t>=0&&st()=='Đã chạy bản mới (build B).'&&$('uBuild').textContent=='B','khong bao ban moi');
 const note=sessionStorage.getItem('robotarm_new');log(`   ban moi -> trang goi tai lai ${nReload} lan, giu lai thong bao "${note}"`);chk(nReload==1&&note=='Đã chạy bản mới (build B).','phai tai lai trang dung 1 lan khi doi ban');
 chk(r.got&&r.got.len==img.length&&r.got.sha1==hex,'du lieu nap sai');
 chk(busy&&lockGo&&bars.size>=3,'tien trinh / khoa khi nap');
 chk(seq.slice(-4).join('|')=='Đang gửi file N%|Đã gửi hết file. ESP32 đang ghi nốt và kiểm tra, đừng tắt nguồn...|Nạp xong. ESP32 đang khởi động lại, trang sẽ tự kết nối lại...|Đã chạy bản mới (build B).','thu tu thong bao khi nap');

 log('C2) Dan file (Cmd+V), keo tha, nho mat khau');
 tab('C');await sleep(30);
 const dp=new DataTransfer();dp.items.add(new File([img],'firmware_ota.bin'));
 document.dispatchEvent(new ClipboardEvent('paste',{clipboardData:dp,bubbles:true,cancelable:true}));await sleep(50);
 const f1=$('uFile').files[0];
 log(`   dan file: tab Cap nhat mo=${!$('pageU').hidden}, o file "${f1&&f1.name}", dong bao "${$('uPick').textContent.slice(0,40)}"`);
 chk(!$('pageU').hidden&&f1&&f1.name=='firmware_ota.bin'&&f1.size==img.length&&/^Đã có file: firmware_ota\.bin/.test($('uPick').textContent),'dan file vao trang');
 const dd=new DataTransfer();dd.items.add(new File([new Uint8Array([1,2,3])],'anh.png'));
 document.dispatchEvent(new DragEvent('drop',{dataTransfer:dd,bubbles:true,cancelable:true}));await sleep(30);
 log(`   tha file anh: "${$('uPick').textContent.slice(0,60)}"`);
 chk($('uFile').files[0].name=='firmware_ota.bin'&&/^Chỉ nhận file \.bin/.test($('uPick').textContent),'tha file khong phai .bin');
 $('uPw').value='';otaInfo();
 log(`   mat khau tu dien sau lan nap dung: "${$('uPw').value}"`);
 chk($('uPw').value=='2712','nho mat khau nap');
 log('D) Khoa sau 5 lan sai');
 const ms=[];for(let k=0;k<5;k++)ms.push(await tryGo('0000'));
 log(`   ${ms.map((x,i)=>`${i+1}: "${x}"`).join(' | ')}`);
 chk(ms.slice(0,4).every((x,i)=>x==`Sai mật khẩu nạp (còn ${4-i} lần thử).`)&&ms[4]=='Nhập sai 5 lần: khóa nạp, thử lại sau 60 giây.','dem sai mat khau');
 let kept='';try{kept=localStorage.getItem('robotarm_otaPw')||''}catch(e){}
 log(`   sau khi sai mat khau, mat khau nho con: "${kept}"`);chk(kept=='','sai mat khau thi phai quen mat khau da nho');
 s=await tryGo('2712');log(`   dung mat khau khi dang khoa: "${s}"`);chk(/^Nhập sai 5 lần: khóa nạp, thử lại sau (59|60) giây\.$/.test(s),'khoa');
}catch(e){fail.push('ngoai le: '+e);return finish()}
chk(nReload==1,'tai lai trang khi khong doi ban');
log('E) Tai lai trang that');
sessionStorage.setItem('t_out',JSON.stringify([out,fail]));trueReload();
})();
</script>
