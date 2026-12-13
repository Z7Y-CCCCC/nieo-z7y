'use strict';
// Shared helpers come from ui.js; this file defines functions only, before init().
let atlasState='', atlasActions=false, atlasPictures=false, atlasAlbum=false, sptArea='';

function resetAtlas(){
 atlasState='';atlasActions=false;atlasPictures=false;atlasAlbum=false;sptArea=''
}
function statusTag(s){return tag(s,s==='原版实测'?'oktag':s==='未打通'||s==='需在线对端'?'warn':s==='仅见资源'?'subtag':'')}
function ownCount(id){return [...D.pets,...D.storagePets].filter(p=>p.id===id).length}
function gameShortcut(r){return Boolean(r.pet||r.item||r.task||r.map||r.go||r.search||r.key==='honor')}
function atlasStats(){
 const a=C.atlas, m=a.metrics;
 return `<div class="atlasStats">${[['主题活动','主题线索',a.groups['主题活动'],'star'],['SPT 头像','SPT 头像',m.bosses,'bolt'],['剧情任务','剧情与任务',a.groups['剧情任务'],'map'],['小游戏','小游戏索引',m.games,'play']].map(([k,t,v,icon])=>`<button type="button" data-do="group" data-id="${e(k)}" aria-pressed="${category===k}"><span class="tile">${ic(icon)}</span><span>${e(t)}<strong>${v}</strong></span></button>`).join('')}</div>`
}
function atlasSelect(id,title,opts,current){
 return `<select id="${id}" aria-label="${e(title)}"><option value="">${e(title)}</option>${Object.entries(opts).map(([k,n])=>`<option value="${e(k)}" ${k===current?'selected':''}>${e(k)} · ${n}</option>`).join('')}</select>`
}
function atlas(){
 const a=C.atlas;
 return `<div class="stack">${atlasStats()}<section class="card pad atlasBox">
 <div class="filters atlasFilters">${search('lookup','搜活动、首领、任务编号或文件名',q)}
 ${atlasSelect('category','全部分类',a.groups,category)}${atlasSelect('atlasState','全部状态',a.states,atlasState)}</div>
 <div class="split wrap atlasToggles"><div class="inline wrap">${check('仅看有 GM 操作的条目','atlasActions',atlasActions)}${check('仅看有图预览','atlasPictures',atlasPictures)}</div><div class="inline wrap"><button type="button" data-do="album" aria-pressed="${atlasAlbum}" class="btn smallbtn albumSwitch ${atlasAlbum?'primary':'secondary'}">${ic('map')}${atlasAlbum?'返回条目列表':'实测相册'}</button>${btn('清除筛选','atlasClear','','smallbtn','reset')}</div></div>
 <div id="results" aria-live="polite">${atlasResults()}</div></section>
 <small class="muted wraptext">${e(a.build)} · 已索引 ${fmt(a.metrics.files)} 个文件。条目按主题或编号归类，不是可玩数量。</small></div>`
}
function sptFilters(){
 if(category!=='SPT 头像')return '';
 const groups=new Map();
 for(const r of C.atlas.entries)if(r.group==='SPT 头像'){
  const area=r.section||'仅头像文件';groups.set(area,(groups.get(area)||0)+1)
  if(r.grade)groups.set('S 级挑战',(groups.get('S 级挑战')||0)+1)
 }
 const order=['帕诺星系','卡兰星系','罗格星系','裂空星系','螺旋星系','S 级挑战','特殊挑战','仅头像文件'];
 const areas=['',...[...groups.keys()].sort((a,b)=>order.indexOf(a)-order.indexOf(b))];
 return `<div class="sptFilters" role="group" aria-label="按原版资料所属入口筛选">${areas.map(k=>`<button type="button" class="btn smallbtn" data-do="sptArea" data-id="${e(k)}" aria-pressed="${sptArea===k}">${e(k||'全部')} · ${k?groups.get(k):C.atlas.metrics.bosses}</button>`).join('')}</div>`
}
function atlasResults(){
 return sptFilters()+matchingEntries()
}
function matchingEntries(){
 const s=q.trim().toLowerCase(),a=C.atlas, size=10;
 const list=a.entries.filter(r=>(!category||r.group===category)&&(!atlasState||r.state===atlasState)&&(!atlasActions||gameShortcut(r))&&(!atlasPictures||entryPhoto(r))&&
  (category!=='SPT 头像'||!sptArea||(sptArea==='S 级挑战'?r.grade:(r.section||'仅头像文件')===sptArea))&&
  (!s||[r.name,r.group,r.key,r.section,r.number,r.pet,r.task,r.item,r.relatedItem,r.relatedItem?I.get(r.relatedItem)?.name:'',...(storyFrames.get(r.key)||[]).map(p=>p.sub),...r.files.map(x=>x.split('/').at(-1))].join(' ').toLowerCase().includes(s)));
 if(/^\d+$/.test(s))list.sort((x,y)=>Number(y.number===+s)-Number(x.number===+s));
 if(atlasAlbum)return sceneAlbum(list);
 page=Math.min(page,Math.max(0,Math.ceil(list.length/size)-1));
 const rows=list.slice(page*size,(page+1)*size),m=a.metrics;
 const tips={'SPT 头像':`实测 ${m.profiles} 个编号，另有 ${m.graded} 张同编号 S 级资料。可设草原练习 ${m.compatible} 种，不解锁成就。`,
  '剧情任务':'专用配置仅 85–88、94。改状态不会播放过场、补发奖励或补齐任务脚本。',
  '小游戏':'机械室的电池测试和喷水测试已通关并领取套装。其余 31 条仅确认资源，不算通关。',
  '首领与对战':'与朋友切磋请在游戏中按 F6。模拟室用于普通练习，不发原服首胜奖励。',
  '主题活动':'能查到面板或过场，不等于原服活动已开放。点详情查看现有证据。',
  '荣誉手册':'精灵 6 项、装备 19 项、其他 22 项。价格抄自原版六页手册，GM 发放不消耗荣誉点。可搜索页签名。',
  '旧报纸':'看到的是文件编号。航行日志加载仍有兼容问题。'};
 if(!rows.length)return empty('没有匹配的内容','试试「雷伊」「魔法派对」或任务编号。',btn('查看全部','atlasClear','','secondary'));
 const cards=rows.map(r=>{
  const owned=r.pet?ownCount(r.pet):0;
  const live=r.task?({1:'进行中',3:'已完成'}[D.tasks[r.task]]||'未接取'):r.pet&&owned?'持有 '+owned+' 只':'';
  const grade=category==='SPT 头像'&&sptArea==='S 级挑战'&&r.grade&&storyFrames.get(r.key)?.[1];
  const picture=grade||entryPhoto(r),badge=picture?photoButton(picture,'',grade?1:0):r.pet?emblem(petInfo(r.pet)):`<span class="tile">${ic(r.task?'map':r.group==='小游戏'?'play':r.group==='旧报纸'?'history':r.group==='首领与对战'?'bolt':'star')}</span>`;
  const sub=r.price?r.section+' · '+fmt(r.price)+' 点 · '+(r.item?'库存 '+fmt(D.items[r.item]):r.pet?'持有 '+owned+' 只':'未匹配'):r.poster?'原版加载时展示':r.group==='SPT 头像'&&r.section?r.section+(r.pet?' · 可设练习':' · 仅查看'):live||((r.files.length?r.files.length+' 个文件':'本地记录')+(gameShortcut(r)?' · 有 GM 操作':''));
  return `<article class="atlasRow"><div class="itemTitle">${badge}<div><h3>${e(r.name)}</h3><small>${picture?`<span class="photoMark">${entryImageLabel(r)}</span>`:''}${e(r.group)} · ${e(sub)}</small></div></div>
  <div class="atlasOps">${statusTag(r.state)}${r.pet?tiny('练习','practice',r.pet,'secondary'):''}${btn('详情','entry',r.key,'smallbtn','right')}</div></article>`
 }).join('');
 return `<div class="split results wrap"><span class="muted">${fmt(list.length)} 项 · ${page*size+1}–${page*size+rows.length}</span><small>${e(tips[category]||'仅见资源 ≠ 已可游玩；状态只针对已核验环节。')}</small></div>${category==='荣誉手册'&&!s?honorGroups():''}${cards}${pagebar(list.length,size)}`
}
function honorRows(spec){
 return (spec.pets||spec.items).map(id=>({id,name:spec.pets?petInfo(id).name:itemInfo(id).name,
  owned:spec.pets?ownCount(id)>0:!!D.items[id]||D.outfit.includes(id)}))
}
function honorGroups(){
 return `<div class="inline wrap honorGroups"><strong>补齐收藏</strong>${Object.entries(C.honorGroups).map(([k,s])=>{
  const rows=honorRows(s),n=rows.filter(v=>v.owned).length;
  return btn(s.title+' '+n+'/'+rows.length,'honorGroup',k,'smallbtn','',S.busy||n===rows.length)
 }).join('')}</div>`
}
function honorGroupDialog(id){
 const s=C.honorGroups[id];if(!s||S.busy)return;
 const rows=honorRows(s),n=rows.filter(v=>!v.owned).length;
 const free=Math.max(0,500-D.storagePets.length),short=s.pets&&free<n;
 const hint=s.pets?'已持有的精灵不重复发放。新增精灵只进仓库，不改首发。可用空位：'+free+'。':'只发放缺少的部件，不自动穿戴。';
 modal('补齐 · '+s.title,rows.map(r=>`<div class="compareLine"><div class="itemTitle">${s.pets?emblem(petInfo(r.id)):itemBadge(itemInfo(r.id))}<div><strong>${e(r.name)}</strong><small>#${r.id}</small></div></div>${tag(r.owned?'已持有':'新增 1',r.owned?'subtag':'')}</div>`).join('')+
  (s.pets?num('新增精灵等级','level',5,1,100):'')+note((short?'仓库空位不足。':'')+hint+'不消耗荣誉点。',short?'warn':''),
  '加入修改 · '+n+(s.pets?' 只':' 件'),f=>change({op:'honor_group',id,...(s.pets?{level:+f.get('level')}:{})}),{off:short||!n});
}
function atlasDetail(key){
 const r=C.atlas.entries.find(x=>x.key===key);if(!r)return;
 let ops='', extra='';
 if(r.key==='honor')ops+=btn('浏览 47 项','honorList','','smallbtn secondary','gift');
 if(r.item){
  const it=itemInfo(r.item);
  extra+=line('对应物品',it.name+' · #'+r.item)+line('当前库存',fmt(D.items[r.item])+' / '+fmt(it.max));
  if((D.items[r.item]||0)<it.max) ops+=tiny('GM 发放','honorGrant',r.item,'secondary');
  if(it.slot||it.furniture) ops+=btn(it.slot?'查看装扮':'查看家具','baseSearch',it.id,'smallbtn','cube')
 }
 if(r.pet){
  const def=petInfo(r.pet),book=D.book[r.pet]||{};
  extra+=line('匹配精灵',def.name+' · #'+r.pet+' · '+typeName(def.type)+'系')+line('当前持有',ownCount(r.pet)+' 只');
  if(book.encountered||book.caught) extra+=line('本地记录','遇见 '+fmt(book.encountered)+' · 捕获 / 发放 '+fmt(book.caught));
  ops+=tiny('设为练习对手','practice',r.pet,'secondary')+tiny('发放精灵','give',r.pet)
 }
 if(r.task){
  extra+=line('任务 #'+r.task,({1:'进行中',3:'已完成'}[D.tasks[r.task]]||'未接取'));
  ops+=tiny('调整任务状态','changeTask',r.task)
 }
 if(r.map)ops+=tiny('设置登录地点','map',r.map,'secondary');
 if(['mini-BatteryTestTask','map-22','map-21','spt-34'].includes(r.key))ops+=btn('查看潜水装','diveSet','','smallbtn','bag');
 if(['mini-WaterGame','map-17','spt-42'].includes(r.key))ops+=btn('查看喷水套装','waterSet','','smallbtn','bag');
 if(C.fieldBosses[r.map])ops+=btn('星球首领设置','field','','smallbtn','bolt');
 if(r.grade||r.map===336)ops+=btn('查看投影练习','fort','','smallbtn','bolt');
 if(r.go)ops+=btn(nav.find(x=>x[0]===r.go)?.[1]||'打开','atlasGo',r.go,'smallbtn','right');
 if(r.search)ops+=btn('查找'+r.search,'atlasItems',r.search,'smallbtn','search');
 if(r.key==='sign'){
  const c=D.calendar;extra+=line(c.month+' 月已签到',c.days.length+' 天')+line('今日状态',c.days.includes(c.day)?'已领取':'未领取')
 }
 const evidence=r.files.length?`<details class="paths"><summary>原包文件 · ${r.files.length}</summary>${r.files.map(s=>`<code>${e(s)}</code>`).join('')}</details>`:'';
 modal(r.name,`<div class="split">${tag(r.group,'subtag')}${statusTag(r.state)}</div>${entryGallery(r)}${note(r.note)}${extra?'<div>'+extra+'</div>':''}${ops?'<div class="inline wrap">'+ops+'</div>':''}${evidence}`,'',null,{cancel:'关闭'})
}
function practiceDialog(id){
 if(!P.has(id)||S.busy)return;
 const r=D.rules,def=P.get(id);
 modal('设置练习对手',petLabel(def,'#'+id+' · '+typeName(def.type)+'系',true)+
  num('对手等级','level',r.opponent===id?r.level:Math.max(1,D.pets[0].level),1,100)+
  note('保存后，到克洛斯星草原点左上角白色活动精灵，再点「接受」。不改变地图外观，不开启原 SPT 特性、成就或掉落。')+
  line('现有倍率保持不变','经验 ×'+r.xp+' · 赛尔豆 ×'+r.coins),
  '加入修改',f=>change({op:'rules',...r,opponent:id,level:+f.get('level')}))
}
function taskDialog(id){
 if(S.busy||id<1||id>1000||(id>=85&&id<=88))return;
 const current=D.tasks[id]||0;
 modal('任务 #'+id,sel('目标状态','status',[[0,'未接取 · 清除进度'],[1,'进行中'],[3,'已完成']],current)+
  note('只改存档状态，不会变出缺失的剧情、奖励或活动。重置会清除该任务的本地进度。','warn'),
  '加入修改',f=>change({op:'task',id,status:+f.get('status')}))
}
function fortPane(){
 const positions=[[47,'左上'],[70,'右侧'],[216,'右上']];
 const cells=positions.map(([id,where])=>{
  const p=petInfo(id),shot=storyFrames.get('spt-'+id)?.[1];
  return `<article>${shot?photoButton(shot,'',1):''}<div class="fortName">${petLabel(p,where+'投影 · #'+id)}</div></article>`
 }).join('');
 const room=storyFrames.get('map-336')?.[0];
 return pane('战斗模拟室 · 336',`<div class="stack">
 <div class="fortIntro">${photoButton(room)}<div><strong>点击投影，进入本地练习战</strong><p class="muted">三个对手沿用原版投影位置。点资料图查看 S 级档案，点精灵看头像。</p></div></div>
 <div class="fortRoster">${cells}</div>
 ${form('fortLevel',`<div class="formgrid fortForm">${num('投影等级','fortLevel',D.fortLevel,1,100,'1–100 级，三处共用。不改变草原设置。')}${check('下次登录直接到模拟室','visit',false)}</div>`,'加入修改')}
 ${note('按普通战斗结算，不含原版 S 级特性、首胜奖励或成就。左侧寄宿岩和中央 AI 暂未打通。')}</div>`,
 link('查看实景','entry','map-336'),'fortPane')
}
function fieldPane(){
 const fields=Object.entries(C.fieldBosses);
 const cards=fields.map(([map,id])=>{
  const suit=map==='22'?C.diveSuit:C.waterSuit;
  const ready=suit.every(n=>D.outfit.includes(n));
  const title=map==='22'?'潜水装':'喷水套装',where=map==='22'?'穿齐后点右上洞口':'先灭火、铺路，再与海盗对话';
  return `<article>${mapPhoto(map)}<div class="fortName stack">${petLabel(petInfo(id),C.maps[map][0])}<p>${where}</p><div class="inline wrap">${btn(title,map==='22'?'diveSet':'waterSet','','smallbtn secondary','bag')}${tag(ready?'已穿齐':'未穿齐',ready?'oktag':'subtag')}</div></div></article>`
 }).join('');
 const opts=[[0,'不变'],...fields.map(([map,id])=>[map,C.maps[map][0]+' · '+petInfo(id).name])];
 return pane('星球首领',`<div class="stack"><div class="fortRoster fieldRoster">${cards}</div>
 ${form('fieldLevel',`<div class="formgrid">${num('首领等级','fieldLevel',D.fieldLevel,1,100,'两处共用，默认 1 级。不影响模拟室与草原。')}${sel('下次登录地点','visitMap',opts,0)}</div>`)}
 ${note('钢牙鲨和里奥斯已在原游戏窗口实测获胜、结算并回图。用 GM 备好装备后，仍需在地图内触发挑战。仅普通结算，不含原服首胜奖励。')}</div>`,'','fieldPane')
}
function grassPane(){
 const choices=C.pets.filter(p=>p.walk);
 return pane('克洛斯星 · 草原野怪',form('grass',`<div class="stack">${note('单独设置草原上游走的三只精灵，不替换左上角的练习对手。已实测点击比比鼠进入战斗；其余形象未逐只核验。')}
 ${D.grass.map((s,i)=>`<div class="habitat"><div class="grassIcon">${emblem(petInfo(s.id))}</div>${sel('位置 '+(i+1),'pet'+i,choices.map(p=>[p.id,p.name+' · #'+p.id]),s.id)}${num('等级','level'+i,s.level,1,100)}</div>`).join('')}</div>`,
 '加入修改',btn('恢复三只皮皮','resetGrass','','smallbtn','reset')))
}
function atlasAct(act,id){
 const n=Number(id);
 if(act==='field'){
  if(dialog.open)closeModal();
  navTo('rules');$('.fieldPane').scrollIntoView({block:'start'});return true
 }
 if(act==='fort'){
  if(dialog.open)closeModal();
  navTo('rules');$('.fortPane').scrollIntoView({block:'start'});return true
 }
 if(act==='sptArea'){
  sptArea=id;page=0;updateResults();
  $$('.sptFilters button').find(b=>b.dataset.id===id)?.focus({preventScroll:true});return true
 }
 if(act==='album'){atlasAlbum=!atlasAlbum;page=0;render();$('.albumSwitch').focus({preventScroll:true});return true}
 if(act==='honorGroup'){honorGroupDialog(n);return true}
 if(act==='honorList'){closeModal();navTo('atlas');category='荣誉手册';render();return true}
 if(act==='honorGrant'){if(!S.busy)itemDialog(n,true);return true}
 if(act==='baseSearch'){closeModal();navTo('base');tab=itemInfo(n).slot?1:0;q=String(n);render();return true}
 if(act==='group'||act==='atlasClear'){
  const old=category;resetAtlas();q='';page=0;category=act==='group'&&old!==id?id:'';render();return true
 }
 if(act==='entry'){atlasDetail(id);return true}
 if(act==='practice'){practiceDialog(n);return true}
 if(act==='changeTask'){taskDialog(n);return true}
 if(act==='atlasGo'){if(dialog.open)closeModal();navTo(id);return true}
 if(act==='atlasItems'){closeModal();navTo('items');tab=1;q=id;readyOnly=false;render();return true}
 if(act==='resetGrass'){change({op:'grass',slots:C.grass});return true}
 return false
}
