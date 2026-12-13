'use strict';
const assert=require('node:assert/strict'),path=require('node:path'),fs=require('node:fs'),{pathToFileURL}=require('node:url');
const {chromium}=require(path.join(process.env.USERPROFILE,'.codex/node_modules/playwright-core'));
const root=path.resolve(process.argv[2]),dir=path.resolve(__dirname,'../verification/audit');
(async()=>{
 const browser=await chromium.launch({headless:true});
 try{
  const page=await browser.newPage({viewport:{width:1420,height:980}});
  const failed=[];page.on('pageerror',e=>failed.push(e.message));page.on('requestfailed',r=>failed.push(r.url().split('/').at(-1)));
  page.on('console',m=>{if(m.type()==='error')failed.push(m.text().slice(0,130))});
  await page.route('**/*',r=>r.request().url().startsWith('file:')?r.continue():r.abort());
  await page.goto(pathToFileURL(path.join(root,'开始使用.html')).href);
  let pictureCount=0;
  for(const width of [1420,390,340]){
   await page.setViewportSize({width,height:width>680?980:844});
   const res=await page.evaluate(async()=>{
    const imgs=[...document.images];imgs.forEach(i=>i.loading='eager');await Promise.all(imgs.map(i=>i.decode()));
    for(const a of document.links)if(a.hash&&a.pathname===location.pathname&&!document.getElementById(a.hash.slice(1)))throw new Error('Missing section');
    return [document.documentElement.scrollWidth,window.innerWidth,imgs.length,document.querySelectorAll('section').length,Array.from(document.links).filter(a=>!a.hash).map(a=>a.href)]
   });
   assert(res[0]<=res[1]+1,JSON.stringify(res.slice(0,4)));assert(res[2]>=22);assert.equal(res[3],7);
   assert.equal(await page.locator('#friends img').count(),5);
   for(const file of ['z7y-launcher.png','room-lobby.png','room-turn.png','frame-pair-ship.webp','frame-pair-won.webp','frame-pair-lost.webp']){
     assert.equal(await page.locator('img[src$="'+file+'"]').count(),1,file);
   }
   if(pictureCount)assert.equal(res[2],pictureCount);pictureCount=res[2];
   for(const a of res[4]){
    if(['https://learn.microsoft.com/zh-cn/windows/wsl/install','https://www.python.org/downloads/windows/'].includes(a))continue;
    assert(a.startsWith('file:'));assert(fs.existsSync(new URL(a)))
   }
   await page.screenshot({path:path.join(dir,'z7y-guide-'+width+'.png')});
   await page.locator('a[href="#routes"]').click();
   assert(await page.evaluate(()=>Math.abs(document.querySelector('#routes').getBoundingClientRect().top)<25));
   await page.locator('a[href="#top"]').click();
  }
  console.log('[ok] local user guide:',pictureCount,'pictures, 7 sections, links, desktop/390/340, no remote fetch');
  await page.goto(pathToFileURL(path.join(root,'功能检查.html')).href);
  const catalog=JSON.parse(fs.readFileSync(path.join(root,'app/gm/content.json'),'utf8'));
  const photos=JSON.parse(fs.readFileSync(path.join(root,'app/verification/audit/preview-report.json'),'utf8'));
  const n=()=>page.locator('article:not([hidden])').count();
  const press=s=>page.locator('[data-filter="'+s+'"]').click();
  assert.equal(await n(),catalog.entries.length);
  assert.equal(await page.locator('#count').innerText(),'389 / 389 项');
  for(const [field,choices] of [['group',catalog.groups],['state',catalog.states]]){
   for(const [label,num] of Object.entries(choices)){
    await page.selectOption('#'+field,label);assert.equal(await n(),num,label)
   }
   await press('');
  }
  await page.check('#photos');assert.equal(await n(),photos.entries);
  const res=await page.evaluate(async()=>{
   const imgs=Array.from(document.images);imgs.forEach(i=>i.loading='eager');
   const grids=new Set([...document.querySelectorAll('figure span')].map(n=>n.style.backgroundImage.split('"')[1]));
   const all=imgs.concat(Array.from(grids,src=>{const img=new Image();img.src=src;return img}));
   await Promise.all(all.map(i=>i.decode()));
   return [imgs.length,grids.size,Array.from(document.links).map(a=>a.href)]
  });
  assert(res[0]>100&&res[1]>0);
  for(const a of res[2]){assert(a.startsWith('file:'));assert(fs.existsSync(new URL(a)))}
  await press('小游戏');assert.equal(await n(),33);
  await page.selectOption('#state','原版实测');assert.equal(await n(),2);
  await page.fill('#q','电池');assert.equal(await n(),1);
  await page.fill('#q','不存在的游戏标题');assert.equal(await n(),0);assert(await page.isVisible('#empty'));
  await press('主题活动');assert.equal(await n(),26);
  await press('bosses');assert.equal(await n(),5);
  assert.equal(await page.locator('article:visible figure img').count(),5);
  const bossNames=(await page.locator('article:visible h2').allTextContents()).join(' ');
  for(const name of ['钢牙鲨','里奥斯','蘑菇怪','雷伊','哈莫雷特'])assert(bossNames.includes(name),name);
  await page.goto(pathToFileURL(path.join(root,'功能检查.html')).href+'#bosses');
  await page.reload();assert.equal(await n(),5);
  await press('pvp');assert.equal(await n(),1);
  assert.match(await page.locator('article:visible h2').innerText(),/好友房间/);
  await page.locator('article:visible summary').click();assert(await page.locator('article:visible li').first().isVisible());
  await press('');
  for(const width of [1420,390,340]){
   await page.setViewportSize({width,height:width>680?980:844});
   assert(await page.evaluate(()=>{document.querySelectorAll('details').forEach(el=>el.open=true);return document.documentElement.scrollWidth<=innerWidth+1}),'report width '+width);
   await page.evaluate(()=>document.querySelectorAll('details').forEach(el=>el.open=false));
   await page.evaluate(()=>scrollTo(0,0));
   if(width!==390)await page.screenshot({path:path.join(dir,'z7y-features-'+width+'.png')});
  }
  assert.deepEqual(failed,[]);
  console.log('[ok] offline search report: all 389 entries, 14 categories, 8 statuses, 162 previews, game/duel search, links, no network');
 } finally{await browser.close()}
})().catch(err=>{console.error(err.message.slice(0,400));process.exitCode=1});
