<script>
(async()=>{
const out=[];let bad=0;
const ok=(c,m)=>{out.push((c?'  ok   ':'  FAIL ')+m);if(!c)bad++};
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
const until=async(f,ms=4000)=>{const t=Date.now();while(Date.now()-t<ms){if(f())return true;await sleep(50)}return false};
const T=window.__T;
$('img').onerror=null;$('img').src='';
await until(()=>S&&S.objects.length);
function clickAt(x,y,type='click'){
 const r=$('cv').getBoundingClientRect();
 $('cv').dispatchEvent(new MouseEvent(type,{bubbles:true,clientX:r.left+x*r.width/S.size[0],clientY:r.top+y*r.height/S.size[1]}));
}
const popShown=()=>$('pop').style.display==='flex';
const choose=name=>[...$('popB').children].find(b=>b.textContent===name).click();
try{
 ok(S.objects.length===T.truth.length,'thay '+S.objects.length+' vat');
 clickAt(...T.truth[0][1]);await sleep(300);
 ok(!popShown(),'che do Xem: bam vao anh khong mo bang chon');
 document.querySelector('#modes [data-m=label]').click();
 ok(!$('cardLabel').classList.contains('hide'),'mo the Gan nhan vat');
 document.querySelector('#cardLabel .frz').click();
 ok(await until(()=>S.frozen),'dung hinh');
 ok($('st').textContent==='Đang dừng hình','nhan trang thai: '+$('st').textContent);
 ok(document.querySelector('#cardLabel .frz').textContent==='Chạy tiếp','nut doi thanh Chay tiep');
 const [shape,c]=T.truth[0];
 clickAt(...c);
 ok(await until(popShown),'bam vao vat mo bang chon hinh');
 ok($('popB').children.length===6&&$('popB').lastChild.textContent==='Không phải vật','bang chon co 5 hinh va nut Khong phai vat');
 choose(NAMES[shape]);
 ok(await until(()=>S.counts[shape]===1),'gan nhan '+shape+' -> so mau tang');
 ok($('msg').textContent.startsWith('Đã lưu mẫu'),'thong bao: '+$('msg').textContent);
 clickAt(150,150);
 ok(await until(()=>$('msg').className==='err'),'bam ra giay trang bao loi: '+$('msg').textContent);
 ok(!popShown(),'bam ra giay trang khong mo bang');
 clickAt(...T.tray);
 ok(await until(()=>$('msg').textContent.startsWith('Đây là khay')),'bam vao khay o che do gan nhan: '+$('msg').textContent);
 $('draw').click();
 for(const p of [[260,180],[320,180],[320,240],[260,240]])clickAt(...p);
 clickAt(260,240);
 ok(poly&&poly.length===4,'ve vien 4 diem (bam trung khong them diem): '+(poly&&poly.length));
 document.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape'}));
 ok(poly===null,'Esc huy ve vien');
 $('draw').click();
 for(const p of [[260,180],[320,180],[320,240],[260,240]])clickAt(...p);
 clickAt(260,240,'dblclick');
 ok(await until(popShown),'bam dup mo bang chon cho vien ve');
 choose('Trụ vuông');
 ok(await until(()=>S.counts.tru_vuong===(shape==='tru_vuong'?2:1)),'luu mau tu vien ve tay');
 ok(poly===null&&!$('draw').classList.contains('on'),'thoat che do ve');
 $('undo').click();
 ok(await until(()=>S.counts.tru_vuong===(shape==='tru_vuong'?1:0)),'hoan tac');
 $('check').click();
 ok(await until(()=>$('checkR').textContent.includes('1/1')),'kiem tra mau: '+$('checkR').textContent);
 document.querySelector('#modes [data-m=tray]').click();
 ok(!$('cardTray').classList.contains('hide')&&$('cardLabel').classList.contains('hide'),'mo the Day khay');
 ok($('trayInfo').textContent.startsWith('Thấy khay'),'thay khay: '+$('trayInfo').textContent);
 for(const [s,p] of Object.entries(T.slots)){
  clickAt(...p);
  if(!await until(popShown)){ok(false,'o '+s+' khong mo bang');continue}
  choose(NAMES[s]);await until(()=>!popShown());await sleep(150);
 }
 ok(await until(()=>(S.trays.khit||[]).length===5),'day du 5 o khay khit');
 ok(await until(()=>S.tray&&S.tray.type==='khit'),'nhan ra khay khit');
 ok([...$('slots').querySelectorAll('.yes')].length===5,'bang o hien 5 dau tick');
 $('tkind').value='rong';$('tkind').onchange();
 ok([...$('slots').querySelectorAll('.yes')].length===0,'khay rong chua day o nao');
 document.querySelector('#modes [data-m=view]').click();
 ok(await until(()=>!S.frozen),'ve che do Xem thi chay tiep');
 const S0=S;
 S={...S0,seg_mode:'bg',bg:{ready:false,left:7.2,total:10,fixed:false}};render();
 ok($('note').className==='learn'&&$('noteT').textContent.includes('còn 8 giây'),'bao dang nhan dien nen: '+$('noteT').textContent);
 ok(Math.abs(parseFloat($('noteP').style.width)-28)<1,'thanh tien trinh: '+$('noteP').style.width);
 ok($('st').textContent.startsWith('Đang nhận diện nền'),'nhan trang thai luc hoc nen: '+$('st').textContent);
 S={...S0,seg_mode:'bg',bg:{ready:true,left:0,total:10,fixed:false}};render();
 ok($('note').className==='done'&&$('noteT').textContent==='Đã nhận diện nền xong, có thể đưa vật vào','bao xong: '+$('noteT').textContent);
 S={...S0,seg_mode:'bg',bg:{ready:true,left:0,total:10,fixed:false,moved:true}};doneUntil=0;render();
 ok($('note').className==='warn'&&$('noteT').textContent.startsWith('Camera bị xê dịch'),'canh bao camera bi doi: '+$('noteT').textContent);
 S={...S0,seg_mode:'dark'};render();
 ok($('note').className==='hide','che do khac khong hien bang bao');
 const tableNote=t=>{S={...S0,seg_mode:'model',work_area:true,decision:null,aim:null,table:t};render();return $('note').className+'|'+$('noteT').textContent};
 ok(tableNote({light:true,level:251,burn:.9}).startsWith('warn|Mặt bàn bị cháy sáng'),'canh bao ban chay sang: '+$('noteT').textContent);
 ok(tableNote({light:true,level:40,burn:0}).startsWith('warn|Ảnh đang quá tối'),'canh bao anh toi: '+$('noteT').textContent);
 ok(tableNote({light:true,level:190,burn:0}).startsWith('hide')&&$('segNote').textContent.startsWith('Đang nhận: bàn sáng'),'bao dang nhan ban sang');
 ok(tableNote({light:false,level:null,burn:0}).startsWith('hide')&&$('segNote').textContent.startsWith('Đang nhận: nền tối'),'bao dang nhan nen toi');
}catch(e){ok(false,'loi JS: '+e)}
out.push('\nKET QUA: '+(bad?bad+' LOI':'TAT CA DAT'));
const pre=document.createElement('pre');pre.id='out';pre.textContent=out.join('\n');document.body.appendChild(pre);
})();
</script>
