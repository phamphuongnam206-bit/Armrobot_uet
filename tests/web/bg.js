<script>
(async()=>{
const out=[],fail=[];const log=(...a)=>out.push(a.join(' '));const chk=(c,s)=>{if(!c)fail.push(s)};
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
const gaps=async(from)=>{const r=await (await fetch('/mock/rx')).json();const h=r.rx.filter(x=>x[1]=='hb'&&x[0]>=from).map(x=>x[0]);return h.slice(1).map((v,i)=>v-h[i])};
const now=async()=>(await (await fetch('/mock/rx')).json()).now;
try{
 await sleep(1500);
 log('Gia lap tab nen: moi setInterval bi ep cham con 1 lan/giay');
 let t=await now();await sleep(4000);let g=await gaps(t);
 log(`   ESP32 dung yen (chi tin WiFi moi 1 s): hb cach ${g.join(', ')} ms -> lon nhat ${Math.max(...g)} ms (nguong firmware 2000)`);
 chk(g.length>=3&&Math.max(...g)<1500,'tab nen, dung yen');
 t=await now();await fetch('/mock/stream?n=40&ms=100');await sleep(3500);g=await gaps(t+300);
 const avg=g.reduce((a,b)=>a+b,0)/g.length;
 log(`   ESP32 dang chay (gui trang thai moi 100 ms): ${g.length+1} lan hb, cach trung binh ${avg.toFixed(0)} ms, lon nhat ${Math.max(...g)} ms`);
 chk(avg<=400&&Math.max(...g)<1100,'tab nen, dang chay');
}catch(e){fail.push('ngoai le: '+e)}
log(fail.length?'KET QUA: LOI -> '+fail.join('; '):'KET QUA: TAT CA DAT');
await fetch('/mock/result',{method:'POST',body:out.join('\n')});
})();
</script>
