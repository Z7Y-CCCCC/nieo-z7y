'use strict';
// Original client display captures only. No Flash loading or remote images.
const pictures=new Map(), storyFrames=new Map();
function indexPictures(){
 pictures.clear();storyFrames.clear();
 const entries=new Map(C.atlas.entries.map(r=>[r.key,r]));
 for(const g of C.previews?.grids||[]){
  g.ids.forEach((id,i)=>{
   const record=g.kind==='pet'?P.get(id):g.kind==='item'?I.get(id):entries.get(id);
   if(!record)return;
   const sub=g.kind==='pet'?typeName(record.type)+'系 · #'+id:g.kind==='item'?(record.slot||record.group)+' · #'+id:record.section+' · '+fmt(record.price)+' 荣誉点';
   const pic={grid:g,i,name:record.name,sub,source:g.source,key:g.kind+':'+id};
   pictures.set(pic.key,pic)
  })
 }
 for(const [key,frames] of Object.entries(C.previews?.scenes||{})){
  const r=entries.get(key);if(!r||!frames.length)continue;
  storyFrames.set(key,frames.map(([file,caption])=>({file,name:r.name,sub:caption,source:r.poster?'原版加载海报 · 不代表活动可玩':'原版实测画面',key:'scene:'+key})))
 }
 // A reward can serve as an exact fallback only for a matched item number.
 for(const r of entries.values()){
  const pic=pictures.get('reward:'+r.key),key='item:'+r.item;
  if(r.item&&pic&&!pictures.has(key))pictures.set(key,{...pic,key,sub:itemInfo(r.item).group+' · #'+r.item})
 }
}
function photoMarkup(pic,full=false){
 if(pic.grid){
  const {cols,rows,file}=pic.grid,x=pic.i%cols,y=Math.floor(pic.i/cols);
  return `<span class="originalSprite"><img src="/previews/${file}" alt="" style="width:${cols*100}%;height:${rows*100}%;left:-${x*100}%;top:-${y*100}%" decoding="async" draggable="false"></span>`
 }
 return `<img class="originalFrame" src="/previews/${full?'frame':'thumb'}-${pic.file}.webp" alt="${e(pic.sub)}" decoding="async" draggable="false">`
}
function photoButton(pic,mode='',index=0){
 if(!pic)return '';
 const label='放大查看'+pic.name+' · '+pic.sub;
 return `<button type="button" class="photo ${pic.grid?'square':'landscape'} ${mode}" data-preview="${e(pic.key)}" data-frame="${index}" aria-label="${e(label)}" aria-haspopup="dialog" title="${e(label)}">${photoMarkup(pic)}</button>`
}
function itemBadge(i,big=false){
 const pic=pictures.get('item:'+i.id);
 return photoButton(pic,big?'largePhoto':'')||`<span class="tile ${i.cat===3?'mint':''}" title="暂无实物预览" aria-label="暂无实物预览">${ic(i.furniture?'cube':i.cat===3?'pet':'bag')}</span>`
}
function entryPhoto(r){
 return pictures.get('reward:'+r.key)||storyFrames.get(r.key)?.[0]||pictures.get('pet:'+r.pet)||pictures.get('item:'+(r.item||r.relatedItem))
}
function sceneAlbum(entries){
 const all=new Map();
 for(const r of entries)for(const [index,pic] of (storyFrames.get(r.key)||[]).entries()){
  if(category==='SPT 头像'&&sptArea==='S 级挑战'&&index!==1)continue;
  if(!all.has(pic.file))all.set(pic.file,{r,pic,index});
 }
 if(!all.size)return empty('没有匹配的实测画面','这里不展示关联精灵或道具图。换个筛选条件，或返回列表查看其他线索。',btn('返回条目列表','album','','secondary'));
 const size=12;
 page=Math.min(page,Math.ceil(all.size/size)-1);
 const rows=[...all.values()].slice(page*size,(page+1)*size);
 return `<div class="split wrap results"><span>原版实测 · ${fmt(all.size)} 张</span><small>同一画面只列一次。点图放大，左右键翻阅本页；打开界面不代表已通关。</small></div>
 <div class="sceneAlbum">${rows.map(({r,pic,index})=>`<article>
  ${photoButton(pic,'',index)}
  <div class="albumCaption"><div><h3>${e(pic.sub)}</h3><small>${e(r.name)}</small></div>${btn('详情','entry',r.key,'smallbtn')}</div>
 </article>`).join('')}</div>${pagebar(all.size,size)}`
}
function entryImageLabel(r){
 const pic=entryPhoto(r);
 if(!pic)return '';
 if(pic.key.startsWith('pet:'))return r.group==='SPT 头像'?'精灵形象':'相关精灵';
 if(pic.key.startsWith('item:'))return '相关物品';
 if(pic.key.startsWith('reward:'))return '手册图标';
 if(r.poster)return '加载海报';
 if(r.group==='SPT 头像')return '原版资料';
 return '实测画面'
}
function entryGallery(r){
 const frames=storyFrames.get(r.key),icon=pictures.get('reward:'+r.key);
 if(frames){
  const options=frames.length>1?`<div class="frameStrip">${frames.map((f,i)=>photoButton(f,'',i)).join('')}</div>`:'';
  return `<section class="eventPhotos"><div class="photoCaption">${icon?photoButton(icon):''}<div><strong>${e(frames[0].sub)}</strong><small>${r.poster?'仅见原版加载海报，不是活动界面':'原版界面'} · ${frames.length} 张 · 点击放大</small></div></div>${frames.length>1?options:photoButton(frames[0],'widePhoto')}</section>`
 }
 const pic=entryPhoto(r);
 if(!pic)return '';
 return `<div class="photoCaption">${photoButton(pic,'largePhoto')}<div><strong>${entryImageLabel(r)} · ${e(pic.name)}</strong><small>${e(pic.source)}中的形象，不是活动画面。</small></div></div>`
}
function mapPhoto(id){return photoButton(storyFrames.get('map-'+id)?.[0],'mapPhoto')}
function previewQueue(el){
 const key=el.dataset.preview;
 const album=el.closest('.sceneAlbum');
 if(album){
  const buttons=[...album.querySelectorAll('button[data-preview]')];
  return [buttons.map(b=>storyFrames.get(b.dataset.preview.slice(6))[+b.dataset.frame]),buttons.indexOf(el)]
 }
 if(key.startsWith('scene:'))return [storyFrames.get(key.slice(6))||[],Number(el.dataset.frame)||0];
 const prefix=key.split(':')[0]+':';
 const parent=el.closest('#results,.dialogbody,.roster,.wornGrid,.decorRows,.panel')||el.parentElement;
 const keys=[...new Set([...parent.querySelectorAll('button[data-preview]')].map(b=>b.dataset.preview).filter(k=>k.startsWith(prefix)&&pictures.has(k)))];
 if(!keys.includes(key))keys.unshift(key);
 return [keys.map(k=>pictures.get(k)).filter(Boolean),Math.max(0,keys.indexOf(key))]
}
function showPicture(el){
 if(pending||document.getElementById('lightbox'))return;
 let [rows,at]=previewQueue(el);
 if(!rows[at])return;
 // A separate native modal preserves an open edit, unsaved fields and scroll.
 const box=document.createElement('dialog');
 box.id='lightbox';box.setAttribute('aria-labelledby','photoTitle');
 box.innerHTML=`<div class="dialoghead"><h2 id="photoTitle"></h2><button class="iconbtn" type="button" data-close-photo aria-label="关闭大图" autofocus>${ic('close')}</button></div>
 <div class="photoStage"></div><div class="photoMeta"><div aria-live="polite"><strong></strong><small></small></div>
 <div class="inline photoNav" ${rows.length>1?'':'hidden'}><button type="button" class="iconbtn" aria-label="上一张">${ic('left')}</button><span class="num"></span><button type="button" class="iconbtn" aria-label="下一张">${ic('right')}</button></div></div>`;
 document.body.appendChild(box);
 const stage=$('.photoStage',box),nav=$$('.photoNav button',box);
 function show(n){
  at=(n+rows.length)%rows.length;const pic=rows[at];
  $('#photoTitle',box).textContent=pic.name;
  $('.photoMeta strong',box).textContent=pic.sub;
  $('.photoMeta small',box).textContent=pic.source+(pic.grid?' · 原图 '+pic.grid.size+' × '+pic.grid.size+' 像素':' · 本地测试角色');
  $('.photoNav .num',box).textContent=(at+1)+' / '+rows.length;
  box.classList.toggle('sceneBox',!pic.grid);
  stage.innerHTML=photoMarkup(pic,true);
  $('img',stage).onerror=()=>{stage.textContent='本地图片无法读取。请重新打开 GM。'}
 }
 const close=()=>box.close();
 $('[data-close-photo]',box).onclick=close;
 nav[0].onclick=()=>show(at-1);nav[1].onclick=()=>show(at+1);
 box.onkeydown=ev=>{
  if(ev.key==='ArrowLeft'||ev.key==='ArrowRight'){ev.preventDefault();show(at+(ev.key==='ArrowLeft'?-1:1))}
  if((ev.metaKey||ev.ctrlKey)&&ev.key.toLowerCase()==='s')ev.preventDefault();
  ev.stopPropagation()
 };
 box.onclick=ev=>{
  if(ev.target!==box)return;
  const b=box.getBoundingClientRect();
  if(ev.clientX<b.left||ev.clientX>b.right||ev.clientY<b.top||ev.clientY>b.bottom)close()
 };
 box.onclose=()=>{box.remove();if(el.isConnected)el.focus({preventScroll:true})};
 show(at);box.showModal()
}
document.addEventListener('click',ev=>{
 const el=ev.target.closest('button[data-preview]');
 if(el&&!el.disabled){ev.preventDefault();showPicture(el)}
});
