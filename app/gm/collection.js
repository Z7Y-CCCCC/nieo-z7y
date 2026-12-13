'use strict';
let dexFilter='',dexWalk=false;
const classNames={1:'物理',2:'特殊',4:'属性'};
const statLabels=['体力','攻击','防御','特攻','特防','速度'];
function resetDex(){dexFilter='';dexWalk=false}
function bookType(id,owned){
 const row=D.book[id]||{};
 if(owned.has(id))return '持有';
 if(row.caught)return '曾获得';
 if(row.encountered||row.killed)return '见过';
 return '未记录'
}
function dexInventory(){return new Set([...D.pets,...D.storagePets].map(p=>p.id))}
function dexFilterbar(){
 const owned=dexInventory(), counts={'持有':0,'曾获得':0,'见过':0,'未记录':0};
 for(const p of C.pets)counts[bookType(p.id,owned)]++;
 return `<div class="split wrap dexCount"><div class="inline wrap"><strong>已持有 ${fmt(counts['持有'])} / ${fmt(C.pets.length)} 种</strong>${tag('含 GM 发放','subtag')}</div>
 <div class="inline wrap">${atlasSelect('dexFilter','全部收集状态',counts,dexFilter)}${check('有地图形象','dexWalk',dexWalk)}</div></div>`
}
function dexResults(query){
 const owned=dexInventory();
 return C.pets.filter(p=>(!category||String(p.type)===category)&&matches(p,query)&&(!dexFilter||bookType(p.id,owned)===dexFilter)&&(!dexWalk||p.walk))
}
function dexCards(rows){
 const owned=dexInventory();
 return `<div class="catalogue dexCards">${rows.map(p=>`<article class="card"><div class="itemTitle">${emblem(p)}<div><h3>${e(p.name)}</h3><small>#${p.id} · ${e(typeName(p.type))}系</small></div></div>
 <div class="split dexStatus"><small>${e(bookType(p.id,owned))}${owned.has(p.id)?' ×'+ownCount(p.id):''}</small>${p.walk?tag('地图','subtag'):''}</div>
 <div class="dexOps">${btn('资料','species',p.id,'smallbtn')}${tiny('发放','give',p.id,'secondary')}</div></article>`).join('')}</div>`
}
function moveCaption(m){
 return (classNames[m.category]||'技能')+' · '+(m.power?'威力 '+m.power:'无基础威力')+' · '+m.pp+' PP'
}
function familyLine(def){
 let before=def;
 const visited=new Set([def.id]);
 while(P.has(before.prev)&&!visited.has(before.prev)){
  visited.add(before.prev);before=P.get(before.prev)
 }
 const cells=[],seen=new Set();let p=before;
 while(p&&!seen.has(p.id)&&cells.length<10){
  seen.add(p.id);
  cells.push(`<div class="smallForm">${emblem(p)}${p.id===def.id?tag(p.name):btn(p.name,'species',p.id,'smallbtn')}</div>`);
  if(!P.has(p.next)||seen.has(p.next))break;
  cells.push(`<span class="muted mini">${p.at?'Lv.'+p.at+' ':''}→</span>`);p=P.get(p.next)
 }
 return cells.length>1?`<section class="picker"><h3>形态资料</h3><div class="inline wrap">${cells.join('')}</div></section>`:''
}
function speciesInfo(id){
 const p=P.get(id);if(!p)return;
 const inParty=D.pets.filter(q=>q.id===id).length,bank=D.storagePets.filter(q=>q.id===id).length;
 const rec=D.book[id]||{};
 const moves=p.moves.map(([mid,lv])=>[M.get(mid),lv]).filter(([m])=>m);
 const known=C.atlas.entries.filter(r=>r.pet===id);
 const profile=storyFrames.get('spt-'+id)?.[0];
 const owned=[...D.pets,...D.storagePets].filter(q=>q.id===id);
 const bottom=`<div class="inline wrap">${tiny('发放','give',id,'secondary')}${tiny('设为练习对手','practice',id)}
 ${p.walk?tiny('放到草原','toGrass',id):''}</div>`;
 const contents=`<div class="split wrap">${petLabel(p,'#'+id+' · '+typeName(p.type)+'系',true)}${tag(bookType(id,dexInventory()))}</div>
 <div>${line('持有位置','背包 '+inParty+' · 仓库 '+bank)}${line('本地记录','遇见 '+fmt(rec.encountered)+' · 战胜 '+fmt(rec.killed))}</div>
 ${owned.length?`<div class="inline wrap">${owned.slice(0,6).map(x=>btn((D.pets.includes(x)?'背包':'仓库')+' Lv.'+x.level+' · 个体 '+x.dv,'train',x.catchTime,'smallbtn','edit')).join('')}${owned.length>6?'<small>其余可在仓库查看</small>':''}</div>`:''}
 ${familyLine(p)}
 ${profile?`<div class="photoCaption">${photoButton(profile)}<div><strong>${e(profile.sub)}</strong><small>点击查看原版 SPT 档案。资料图不代表已开放原关卡。</small></div></div>`:''}
 <section class="picker"><h3>种族值</h3><div class="baseStats">${p.base.map((x,i)=>`<div><small>${statLabels[i]}</small><strong>${fmt(x)}</strong></div>`).join('')}</div></section>
 ${known.length?`<div class="inline wrap">${known.map(r=>btn(r.name,'entry',r.key,'smallbtn','star')).join('')}</div>`:''}
 <section class="picker"><h3>按等级可学技能 · ${moves.length}</h3>
 <div class="learnList">${moves.map(([m,lv])=>`<div class="learnRow"><span class="num">Lv.${lv}</span><div><strong>${e(m.name)}</strong><small>${e(moveCaption(m))}</small></div><small class="${m.effect==='附加效果未还原'?'unconfirmed':''}">${e(m.effect)}</small></div>`).join('')||'<p>没有已匹配的可学技能。</p>'}</div>
 <small>按本地技能表显示；未还原的附加效果不会按原服规则结算。</small></section>`;
 modal('精灵资料',contents,'',null,{large:true,foot:bottom,cancel:'关闭'})
}
function placeOnGrass(id){
 const p=P.get(id);if(!p?.walk||S.busy)return;
 modal('放到克洛斯星草原',petLabel(p,'#'+p.id+' · '+typeName(p.type)+'系',true)+
  sel('替换位置','slot',D.grass.map((x,i)=>[i,'位置 '+(i+1)+' · '+petInfo(x.id).name+' Lv.'+x.level]),0)+
  num('野怪等级','level',Math.max(1,D.pets[0].level),1,100)+note('仅替换选中的一个野怪位置，不改另外两个位置或左上角的活动精灵。'),
  '加入修改',f=>change({op:'grass',slots:D.grass.map((s,k)=>k===+f.get('slot')?{id,level:+f.get('level')}:s)}))
}
function moveSummary(){
 const target=$('#moveEffects');if(!target)return;
 const lost=chosen.map(id=>M.get(id)).filter(m=>m&&m.effect==='附加效果未还原');
 target.innerHTML=lost.length?note('附加效果未还原：'+lost.map(m=>m.name).join('、')+'。保留基础伤害；无基础威力的招式可能没有作用。','warn'):'';
 target.hidden=!lost.length
}
function trainingPreview(){
 const lv=+$('[name=level]',dialog).value,dv=+$('[name=dv]',dialog).value;
 const values=C.ev.map(k=>+$('[name='+k+']',dialog).value);
 const box=$('#previewStats');if(!box)return;
 const good=(v,lo,hi)=>Number.isInteger(v)&&v>=lo&&v<=hi;
 if(!good(lv,1,100)||!good(dv,0,31)||!values.every(v=>good(v,0,255))||values.reduce((a,b)=>a+b,0)>510){
  box.innerHTML='<small>请先检查等级、个体值和学习力。</small>';return
 }
 box.innerHTML=editing.base.map((v,i)=>`<div><small>${statLabels[i]}</small><strong>${fmt(Math.floor((v*8+dv*4+values[i])*lv/400)+(i===0?lv+10:5))}</strong></div>`).join('')
}
