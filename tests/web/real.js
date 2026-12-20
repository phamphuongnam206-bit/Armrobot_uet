<script>
(async()=>{
const out=[],fail=[];const log=(...a)=>out.push(a.join(' '));const chk=(c,s)=>{if(!c)fail.push(s)};
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
const until=async(f,max=8000)=>{const t0=Date.now();while(Date.now()-t0<max){if(f())return Date.now()-t0;await sleep(20)}return -1};
const mock=async u=>(await fetch('/mock/'+u)).json();
const st=()=>$('uSt').textContent;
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
 chk($('uBuild').textContent=='A'&&$('uSize').textContent=='960 KB'&&$('uFree').textContent=='1.280 KB','thong tin OTA');
 const setFile=b=>{const d=new DataTransfer();d.items.add(new File([b],'firmware.bin'));$('uFile').files=d.files};
 const tryGo=async pw=>{$('uPw').value=pw;await otaGo();return st()};
 let s=await tryGo('2712');log(`   chua chon file: "${s}"`);chk(s=='Chọn file firmware.bin trước.','chua chon file');
 setFile(new Uint8Array([0x50,0x4b,3,4,0,0]));s=await tryGo('2712');log(`   file zip: "${s}"`);chk(s.startsWith('File không phải firmware ESP32.'),'file sai');
 const big=new Uint8Array(1400*1024);big[0]=0xE9;setFile(big);s=await tryGo('2712');log(`   file 1,4 MB: "${s}"`);chk(/lớn hơn chỗ trống 1\.280 KB/.test(s),'file qua lon');
 const img=new Uint8Array(960*1024);for(let i=0;i<img.length;i++)img[i]=(i*2654435761>>>13)&255;img[0]=0xE9;setFile(img);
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
 chk(r.got&&r.got.len==img.length&&r.got.sha1==hex,'du lieu nap sai');
 chk(busy&&lockGo&&bars.size>=3,'tien trinh / khoa khi nap');
 chk(seq.slice(-4).join('|')=='Đang gửi file N%|Đã gửi hết file. ESP32 đang ghi nốt và kiểm tra, đừng tắt nguồn...|Nạp xong. ESP32 đang khởi động lại, trang sẽ tự kết nối lại...|Đã chạy bản mới (build B).','thu tu thong bao khi nap');

 log('D) Khoa sau 5 lan sai');
 const ms=[];for(let k=0;k<5;k++)ms.push(await tryGo('0000'));
 log(`   ${ms.map((x,i)=>`${i+1}: "${x}"`).join(' | ')}`);
 chk(ms.slice(0,4).every((x,i)=>x==`Sai mật khẩu nạp (còn ${4-i} lần thử).`)&&ms[4]=='Nhập sai 5 lần: khóa nạp, thử lại sau 60 giây.','dem sai mat khau');
 s=await tryGo('2712');log(`   dung mat khau khi dang khoa: "${s}"`);chk(/^Nhập sai 5 lần: khóa nạp, thử lại sau (59|60) giây\.$/.test(s),'khoa');
}catch(e){fail.push('ngoai le: '+e)}
log(fail.length?'KET QUA: LOI -> '+fail.join('; '):'KET QUA: TAT CA DAT');
await fetch('/mock/result',{method:'POST',body:out.join('\n')});
})();
</script>
