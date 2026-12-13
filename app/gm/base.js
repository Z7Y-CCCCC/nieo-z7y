'use strict';
// Base and wardrobe share the inventory; deployed objects are not bag stock.
const baseFixtures=()=>D.placed.filter(x=>x.id>=500501&&x.id<600000);
const baseInventory=id=>Math.max(0,D.items[id]||0);
const baseIndex=i=>D.placed.find(x=>x.index===i);
const roomClamp=(n,lo,hi)=>Math.max(lo,Math.min(hi,n));
function roomDrawing(selected=null){
 const markers=baseFixtures().map((f,i)=>{
  if(selected&&selected.index===f.index)return '';
  if(!Number.isFinite(f.x)||!Number.isFinite(f.y))return '';
  const x=roomClamp(f.x,25,935),y=roomClamp(f.y,124,498);
  return `<g transform="translate(${x} ${y})"><title>${e(itemInfo(f.id).name)}</title><circle r="24" class="decorPin"/><text y="8">${i+1}</text></g>`
 }).join('');
 return `<svg class="roomDrawing" viewBox="0 95 960 430" role="img" aria-label="个人基地摆设位置示意，不是游戏画面">
  <defs><pattern id="${selected?'editGrid':'floorGrid'}" width="60" height="60" patternUnits="userSpaceOnUse"><path d="M0 60V0H60" fill="none" stroke="#b8c9dc" stroke-width="1.8"/></pattern></defs>
  <rect width="960" y="95" height="430" rx="30" fill="#eef4fc"/>
  <path d="M60 485V230Q60 155 140 155H820Q900 155 900 230V485Z" fill="#d9e6fa" stroke="#9bb3d0" stroke-width="3"/>
  <rect x="90" y="180" width="780" height="270" rx="9" fill="url(#${selected?'editGrid':'floorGrid'})"/>
  <path d="M365 138H595M386 150H574" fill="none" stroke="#90a9c8" stroke-linecap="round" stroke-width="8"/>
  <path d="M405 489H555" stroke="#75a4f4" stroke-linecap="round" stroke-width="11"/>
  ${markers}${selected?`<g id="newPin" transform="translate(${selected.x} ${selected.y})"><circle r="33" fill="#1f5af0" opacity=".2"/><circle r="24" fill="#164bd9"/><path d="M-10 0H10M0 -10V10" stroke="white" stroke-width="5" stroke-linecap="round"/></g>`:''}</svg>`
}
function baseLayout(){
 const fixtures=baseFixtures();
 const shape=D.placed.find(x=>x.id>=500001&&x.id<500100);
 const rows=fixtures.map((f,i)=>{
  const it=itemInfo(f.id);
  return `<div class="baseRow"><div class="itemTitle">${tag(i+1,'subtag')}${itemBadge(it)}<div><strong>${e(it.name)}</strong><small>横 ${f.x}　纵 ${f.y}${f.status?'　工作中':''}</small></div></div>
  <div class="inline">${it.furniture?tiny('移动','reposition',f.index)+btn('收回','collect',f.index,'smallbtn','',S.busy||!!f.status):tag('保留原状','subtag')}</div></div>`
 }).join('');
 return `<section class="card pad baseLayout"><div><div class="split wrap"><h3>${shape?e(itemInfo(shape.id).name):'个人基地'}</h3>${tag('位置示意','subtag')}</div>${roomDrawing()}</div>
 <div>${head('已摆放 · '+fixtures.length,'')}<div class="decorRows">${rows||'<p class="muted">还没有摆放家具。先从下方挑一件，再选择摆放位置。</p>'}</div></div></section>`
}
function suitDialog(water=false){
 const pieces=(water?C.waterSuit:C.diveSuit).map(itemInfo);
 const title=water?'喷水套装':'潜水装';
 const section=water?'mini-WaterGame':'mini-BatteryTestTask';
 const worn=D.outfit.map(itemInfo),full=pieces.every(p=>D.outfit.includes(p.id));
 const missing=pieces.filter(p=>!D.outfit.includes(p.id)&&!baseInventory(p.id)).length;
 const rows=pieces.map(p=>{
  const active=D.outfit.includes(p.id),other=worn.find(w=>w.slot===p.slot&&w.id!==p.id);
  return `<div class="compareLine"><div class="itemTitle">${itemBadge(p)}<div><strong>${e(p.name)}</strong><small>${e(p.slot)} · #${p.id}${other?' · 穿上将换下'+e(other.name):''}</small></div></div>${tag(active?'已穿戴':baseInventory(p.id)?'在仓库':'缺 1 件',active?'oktag':'subtag')}</div>`
 }).join('');
 const photo=storyFrames.get(section)?.[0];
 const intro=water?'火山星 · 山洞解谜装扮':'海洋星 · 海底通行装扮';
 const tip=water?'选右边的蓝色装置，完成喷水测试。':'选左边的潜水装，完成电池测试。';
 const info=`<div class="photoCaption">${photoButton(photo)}<div><strong>${intro}</strong><small>想自己领取？去机械室左边的特殊装置领取舱，${tip}</small></div></div>`;
 const choices=full||S.busy?'':(missing?sel('本次操作','mode',[['stock','只补齐缺少的 '+missing+' 件'],['equip','补齐缺件并穿上整套']],'stock'):'');
 const destination=water?'里奥斯':'钢牙鲨';
 const hint=full?'三件已穿齐。也可从 SPT → 帕诺星系 → '+destination+' → 现在就去。':
  (water&&D.map===22?'若要穿戴，请先把登录地点从海底改到其他地图。':'只补缺件，不扣赛尔豆，不改任务记录。穿戴会换下同部位的旧装扮，旧装扮留在仓库。');
 modal(title+' · 3 件',info+`<div class="divePieces">${rows}</div>`+choices+note(hint),
  full||S.busy?'':missing?'加入修改':'穿上整套',f=>change({op:water?'water_suit':'dive_suit',equip:!missing||f.get('mode')==='equip'}),
  {cancel:'关闭',foot:!full||S.busy?'':tiny(water?'下次到山洞':'下次到海底','map',water?17:22,'secondary')})
}
function wornLayout(){
 const slots=['头部','眼部','身体','手部','脚部','坐骑','背景'];
 const active=D.outfit.map(itemInfo);
 return pane('当前穿戴 · '+active.length,`<div class="wornGrid">${slots.map(slot=>{
  const w=active.find(v=>v.slot===slot);
  return `<div class="wornSlot ${w?'on':''}"><small>${slot}</small>${w?itemBadge(w):''}<strong>${w?e(w.name):'—'}</strong>${w?tiny('脱下','takeoff',w.id):''}</div>`
 }).join('')}</div>`+active.filter(w=>!w.slot).map(w=>note(w.name+' 的部位或资源未匹配，请在游戏中调整。','warn')).join('')+
 `<div class="suitShortcuts">${[['diveSet','潜水装','海洋星',C.diveSuit],['waterSet','喷水套装','火山星',C.waterSuit]].map(([op,name,place,ids])=>
  `<article><div class="inline">${ids.map(id=>itemBadge(itemInfo(id))).join('')}</div><div class="split wrap"><small>${place} · 已穿 ${ids.filter(id=>D.outfit.includes(id)).length}/3</small>${btn(name+' · 3 件',op,'','smallbtn secondary','bag')}</div></article>`).join('')}</div>`)
}
let pictureWall=true;
function base(){
 const wardrobe=tab===1;
 const groups=wardrobe?['头部','眼部','身体','手部','脚部','坐骑','背景']:[];
 const options=[['','全部'],['held','有库存'],['unused','未持有'],['ordinary','不含超能专属'],['vip','超能专属'],...groups.map(x=>[x,x])];
 const count=C.items.filter(i=>wardrobe?i.slot:i.furniture).length;
 return `<div class="stack">${tabs()}${wardrobe?wornLayout():baseLayout()}
 <section class="card pad">
 <div class="split wrap"> <h3>${wardrobe?'装扮目录':'家具目录'} · ${fmt(count)}</h3><small>${wardrobe?'同一部位只穿一件，换下的服装仍保留在仓库。':'摆放从库存扣除，收回后返还。'}</small></div>
 <div class="baseSearch">${search('lookup',wardrobe?'搜索装扮名称或编号':'搜索家具名称或编号',q)}
 <select id="category" aria-label="筛选物品">${options.map(([v,label])=>`<option value="${e(v)}" ${category===v?'selected':''}>${label}</option>`).join('')}</select></div>
 <div class="split wrap browseOptions"><div class="inline wrap">${check('看图挑选','pictureWall',pictureWall)}${check('仅看有预览的物品','onlyPictures',onlyPictures)}</div><small>点图放大，左右键切换</small></div>
 <div id="results">${baseResults()}</div></section>
 ${note(wardrobe?'只列原包中有图标、穿戴模型和部位记录的服装；套装加成、特殊动作未逐件核对。':'只列原包中有图标和摆放模型的个人家具，不更换房型。摆放图只表示坐标，尺寸、交互和遮挡请进游戏确认。')}</div>`
}
function baseResults(){
 const wardrobe=tab===1;
 const placed=new Set(baseFixtures().map(x=>x.id));
 const owned=i=>baseInventory(i.id)>0||(wardrobe?D.outfit.includes(i.id):placed.has(i.id));
 const list=C.items.filter(i=>(wardrobe?i.slot:i.furniture)&&matches(i,q.trim())&&(!onlyPictures||pictures.has('item:'+i.id))&&
  (!category||(category==='held'?baseInventory(i.id)>0:category==='unused'?!owned(i):category==='ordinary'?!i.vipOnly:category==='vip'?i.vipOnly:category===i.slot)));
 list.sort((a,b)=>Number(b.id===+q)-Number(a.id===+q)||Number(owned(b))-Number(owned(a))||a.id-b.id);
 const size=pictureWall?30:12;page=Math.min(page,Math.max(0,Math.ceil(list.length/size)-1));
 if(!list.length)return empty('没有匹配的物品',onlyPictures?'试试取消「仅看有预览的物品」，部分原版物品没有可辨认的图片。':'请换个名称、编号或筛选条件。');
 const rows=list.slice(page*size,(page+1)*size);
 return `<div class="split results"><small>找到 ${fmt(list.length)} 项</small><small>${page*size+1}–${page*size+rows.length}</small></div>
 <div class="${pictureWall?'pictureWall':'baseList'}">${rows.map(i=>{
  const n=baseInventory(i.id),worn=wardrobe&&D.outfit.includes(i.id);
  const op=worn?tiny('脱下','takeoff',i.id):n?tiny(wardrobe?'穿戴':'摆放',wardrobe?'wear':'place',i.id,'secondary'):tiny('发放 1 件','baseGive',i.id);
  if(pictureWall){
   const pic=pictures.get('item:'+i.id),status=worn?'已穿戴':placed.has(i.id)?'已摆放':n?'库存 '+n:'未持有';
   return `<article class="showcase"><div class="itemArt">${pic?photoButton(pic):'<span class="unavailablePhoto">'+ic(wardrobe?'person':'cube')+'暂无预览</span>'}</div>
    <div class="showcaseText"><strong>${e(i.name)}</strong><small>#${i.id}${wardrobe?' · '+e(i.slot):''}${i.vipOnly?' · 超能专属':''}</small></div>
    <div class="split wrap"><small class="${worn||n||placed.has(i.id)?'inBag':''}">${status}</small>${op}</div></article>`
  }
  return `<article class="baseRow"><div class="itemTitle">${itemBadge(i)}<div><strong>${e(i.name)}</strong><small>#${i.id} · ${wardrobe?e(i.slot)+' · ':''}库存 ${n}${worn?' · 已穿戴':placed.has(i.id)?' · 已摆放':''}${i.vipOnly?' · 超能专属':''}</small></div></div>${op}</article>`
 }).join('')}</div>${pagebar(list.length,size)}`
}
function placement(it,old){
 const occupied=new Set(baseFixtures().map(v=>v.x+'-'+v.y));
 const dest=old||[350,280,390,220,435].flatMap(y=>[500,340,660,200,800].map(x=>({x,y}))).find(v=>!occupied.has(v.x+'-'+v.y))||{x:480,y:320};
 const action=old?'reposition':'place';
 modal((old?'移动':'摆放')+' · '+it.name,`<div class="photoCaption">${itemBadge(it,true)}<p class="muted">点示意图选择位置，或直接输入坐标。蓝色加号是新位置。</p></div>
 <div id="roomPicker">${roomDrawing(dest)}</div><div class="formgrid">${num('横坐标','x',dest.x,90,870)}${num('纵坐标','y',dest.y,180,450)}</div>
 ${!D.placed.length?note('第一次布置会同时从库存取出默认房型。'):''}`,'加入修改',f=>change({op:action,id:it.id,index:old?.index,x:+f.get('x'),y:+f.get('y')}));
 const svg=$('#roomPicker svg'),x=$('[name=x]',dialog),y=$('[name=y]',dialog);
 function mark(){$('#newPin').setAttribute('transform','translate('+roomClamp(+x.value,90,870)+' '+roomClamp(+y.value,180,450)+')')}
 x.oninput=mark;y.oninput=mark;
 svg.onclick=ev=>{
  const p=new DOMPoint(ev.clientX,ev.clientY).matrixTransform(svg.getScreenCTM().inverse());
  x.value=roomClamp(Math.round(p.x),90,870);y.value=roomClamp(Math.round(p.y),180,450);mark()
 }
}
function baseAct(op,n){
 if(op==='diveSet'||op==='waterSet'){suitDialog(op==='waterSet');return true}
 if(!['baseGive','wear','takeoff','place','reposition','collect'].includes(op))return false;
 if(S.busy)return true;
 if(op==='baseGive'&&itemInfo(n).vipOnly)itemDialog(n,true);
 else if(op==='baseGive')change({op:'item',id:n,count:1,add:true});
 else if(op==='wear'||op==='takeoff')change({op,id:n});
 else if(op==='place')placement(itemInfo(n));
 else{const old=baseIndex(n);if(!old)return true;
  if(op==='collect')change({op,id:old.id,index:n});else placement(itemInfo(old.id),old)
 }
 return true
}
