// Independent Chromium exercise. Only verification/gm-qa.py can select the test fixture.
const path=require('path'),fs=require('fs'),assert=require('node:assert/strict');
const {spawn}=require('child_process'), readline=require('readline');
const {chromium}=require(path.join(process.env.USERPROFILE,'.codex/node_modules/playwright-core'));
const here=__dirname, output=path.join(here,'audit');
const qa=spawn('python',['-B','-I','-X','utf8','-u',path.join(here,'gm-qa.py'),...process.argv.slice(2).filter(s=>!['--gallery','--catalog','--no-shots'].includes(s))],{windowsHide:true,stdio:['ignore','pipe','pipe']});
qa.stderr.on('data',b=>process.stderr.write(b));
const ready=new Promise((ok,no)=>{readline.createInterface({input:qa.stdout}).once('line',ok);qa.once('exit',c=>no(new Error('QA server stopped: '+c)))});
(async()=>{
 let browser,page;const bad=[];
 try{
  const launch=await ready;
  if(!/^http:\/\/127\.0\.0\.1:\d+\/#/.test(launch))throw Error('Invalid QA launcher');
  browser=await chromium.launch({headless:true});page=await browser.newPage({viewport:{width:1400,height:920},reducedMotion:'reduce'});
  await page.route('**/*',r=>r.request().url().startsWith(new URL(launch).origin+'/')?r.continue():r.abort());
  page.on('pageerror',err=>bad.push('page: '+err.message));page.on('console',m=>{if(m.type()==='error'&&!m.text().includes('status of 400'))bad.push('console: '+m.text())});
  page.setDefaultTimeout(15000);
  const $=sel=>page.locator(sel);
  const click=async(sel)=>{await $(sel).first().click();await idle()};
  const idle=async()=>{await page.waitForFunction(()=>!document.body.classList.contains('busy'),null,{timeout:120000})};
  const shot=async(name,fullPage=true)=>{
   if(process.argv.includes('--no-shots')||process.argv.includes('--catalog'))return;
   await page.evaluate(async()=>{await Promise.all([...document.images].map(i=>i.decode()))});
   await page.screenshot({path:path.join(output,'gm-'+name+'.png'),animations:'disabled',fullPage})
  };
  const nav=async(id)=>{if(await $('#menu').isVisible())await click('#menu');await click('#nav [data-id="'+id+'"]');await page.waitForFunction(()=>!document.body.classList.contains('menu'))};
  const act=a=>'[data-do="'+a+'"]';
  const modal=async()=>{await click('#confirmBtn');await $('dialog').waitFor({state:'hidden'})};
  const noOverflow=async(name)=>{const dims=await page.evaluate(()=>[document.documentElement.scrollWidth,innerWidth,document.querySelector('dialog[open]')?.scrollWidth||0,document.querySelector('dialog[open]')?.clientWidth||0]);assert(dims[0]<=dims[1]+1&&dims[2]<=dims[3]+1,name+': '+dims)};
  const liveGallery=process.argv.includes('--gallery-readonly');
  await page.goto(launch);await $('#main h1').waitFor({timeout:90000});assert((await $('#rolebox').innerText()).includes('Orbit'));await shot(liveGallery?'gallery-locked-home':'home');
  if(process.argv.includes('--catalog')){
   await nav('atlas');
   const catalog=JSON.parse(fs.readFileSync(path.join(here,'..','gm','content.json'),'utf8'));
   const result=await page.evaluate(async doc=>{
    const start=performance.now(),byId=new Map(doc.entries.map(v=>[v.key,v]));
    const get=s=>document.querySelector(s),all=s=>[...document.querySelectorAll(s)];
    const check=(ok,why)=>{if(!ok)throw Error(why)};
    const photos=new Set(),count={},visited=new Set(),screens=new Set();
    let pages=0,refs=0;
    function change(sel,value){
     const el=get(sel);check(el,'missing filter: '+sel);el.value=value;
     el.dispatchEvent(new Event('change',{bubbles:true}));
    }
    for(const [group,size] of Object.entries(doc.groups)){
     change('#category',group);
     let n=0;
     for(let k=0;k<Math.ceil(size/10);k++){
      if(k)change('#jumpPage',String(k));
      const entries=all('#results .atlasRow [data-do="entry"]');
      check(entries.length===Math.min(10,size-10*k),'page size '+group+'/'+k);
      pages++;
      for(const entry of entries){
       const id=entry.dataset.id,r=byId.get(id);
       check(r&&r.group===group&&!visited.has(id),'duplicate or unknown row '+id);
       const row=entry.closest('.atlasRow');
       check(row.querySelector('h3').textContent===r.name&&row.textContent.includes(r.state),'card '+id);
       if(row.querySelector('[data-preview]'))photos.add(id);
       entry.click();
       const modal=get('dialog#dialog[open]');
       check(modal&&get('#modal-title').textContent===r.name,'dialog '+id);
       check(modal.textContent.includes(r.note)&&modal.textContent.includes(r.state),'note '+id);
       const paths=all('#dialog .paths code').map(e=>e.textContent);
       check(JSON.stringify(paths)===JSON.stringify(r.files),'wrong source list '+id);
       refs+=paths.length;
       if(r.files.length){get('#dialog .paths summary').click();check(get('#dialog .paths').open,'paths toggle '+id)}
       for(const i of all('#dialog img'))if(i.src)screens.add(i.src);
       if(id==='pvp')check(modal.textContent.includes('F6')&&modal.textContent.includes('未实测'),'pair status');
       get('#dialog [data-do="cancel"]').click();check(!get('#dialog[open]'),'close '+id);
       visited.add(id);n++;
      }
      if(k%4===0)await new Promise(resolve=>requestAnimationFrame(resolve));
     }
     check(n===size,'group total '+group);count[group]=n;
    }
    get('[data-do="atlasClear"]').click();
    let stateTotal=0;
    for(const [state,n] of Object.entries(doc.states)){
     change('#atlasState',state);
     check(n?get('#results .results').textContent.includes(n+' 项'):!all('.atlasRow').length,'status filter '+state);
     stateTotal+=n;
    }
    check(visited.size===byId.size&&stateTotal===visited.size,'catalogue totals');
    const todo=[...screens];
    async function decode(){
     while(todo.length){const img=new Image();img.src=todo.pop();await img.decode();check(img.naturalWidth>0,'empty preview')}
    }
    await Promise.all([decode(),decode(),decode(),decode()]);
    return {cards:visited.size,pages,groups:count,statusFilters:Object.keys(doc.states).length,sourceReferences:refs,
     visiblePreviewCards:photos.size,uniqueDetailImages:screens.size,seconds:Math.round(performance.now()-start)/1000,
     scope:'仅验证 GM 条目、状态、详情、文件关联与图片；不是游戏玩法或通关。'};
   },catalog);
   assert.deepEqual(bad,[]);assert.equal(result.cards,389);assert.equal(result.groups['小游戏'],33);
   fs.writeFileSync(path.join(output,'catalog-ui.json'),JSON.stringify(result,null,2)+'\n');
   console.log('[ok] GM catalogue',JSON.stringify(result));return
  }
  if(process.argv.includes('--gallery')){
   await require('./preview-ui.cjs')({page,$,click,shot,nav,noOverflow,assert});
   assert.deepEqual(bad,[]);return
  }
  if(process.argv.includes('--readonly')||liveGallery){
   assert(await $('#review').isDisabled());assert(await $(act('credit')).isDisabled());
   await nav('give');assert(await $(act('give')).first().isDisabled());
   await $('#lookup').fill('小火猴');await click('[data-do=species][data-id="7"]');
   assert(await $('dialog [data-do=toGrass]').isDisabled());await page.keyboard.press('Escape');
   await nav('base');assert(await $(act(liveGallery?'place':'baseGive')).first().isDisabled());
   await click('[data-do=tab][data-id="1"]');assert(await $(act(liveGallery?'wear':'takeoff')).first().isDisabled());
   if(liveGallery){
    await nav('items');await $('#lookup').fill('300001');assert(await $(act('item')).first().isDisabled());await click('[data-preview="item:300001"]');
    assert(await $('#lightbox[open]').isVisible());await page.keyboard.press('Escape');await $('#lightbox').waitFor({state:'detached'});
   }
   await nav('atlas');await click('[data-do=entry][data-id=leiyi]');
   assert(await $('dialog [data-do=practice]').isDisabled());assert(await $('dialog [data-do=give]').isDisabled());
   await page.keyboard.press('Escape');await nav('party');await shot(liveGallery?'gallery-locked':'readonly');assert.deepEqual(bad,[]);
   console.log('[ok] game lock shown; GM buttons read-only');return
  }
  const saveCount=async n=>assert((await $('#review').innerText()).includes('('+n+')'));
  await click(act('credit'));await saveCount(1);await click(act('undo'));assert(await $('#review').isDisabled());
  await nav('profile');const nickname=$('form[data-form=profile] input[name=nick]');await nickname.fill('这是一个肯定过长的角色名称');
  await click('form[data-form=profile] button[type=submit]');assert((await $('#toast').innerText()).includes('16'));assert((await nickname.inputValue()).includes('肯定'));
  await nickname.fill('Orbit');await $('input[name=coins]').fill('1200000');await $('input[name=expPool]').fill('20000');
  await click('form[data-form=profile] button[type=submit]');await saveCount(1);
  await nav('give');await $('#lookup').fill('绝对不存在的条目');await $('text=没有符合条件的精灵').waitFor();await $('#lookup').fill('');
  await $('#dexFilter').selectOption('持有');await $('[name=dexWalk]').check();
  assert.equal(await $('[data-do=species][data-id="7"]').count(),1);
  await shot('collection');await click('[data-do=species][data-id="7"]');
  assert.equal(await $('dialog .baseStats strong').count(),6);
  assert((await $('dialog .learnList').innerText()).includes('抓'));
  assert((await $('dialog').innerText()).includes('烈火猴'));
  await shot('species');await click('dialog [data-do=toGrass]');
  await $('dialog [name=level]').fill('8');await modal();await saveCount(2);
  await nav('rules');assert.equal(await $('[name=pet0]').inputValue(),'7');assert.equal(await $('[name=level0]').inputValue(),'8');
  await click(act('undo'));await saveCount(1);await nav('give');await $('#lookup').fill('雷伊');
  await shot('search');await click('[data-do=give][data-id="70"]');await click('[data-do=ev][data-id=special]');
  await $('dialog input[name=ev_hp]').fill('1');await click('#confirmBtn');assert((await $('#modalError').innerText()).includes('510'));
  await $('dialog input[name=ev_hp]').fill('0');await $('dialog input[name=level]').fill('68');
  const hp68=Number(await $('#previewStats strong').first().innerText());
  await $('dialog input[name=level]').fill('100');await click(act('autoMoves'));
  assert.equal(await $('#previewStats strong').count(),6);assert(hp68>0&&hp68<283);assert.equal(await $('#previewStats strong').first().innerText(),'283');
  await shot('training');await modal();await saveCount(2);
  await nav('party');assert((await $('#main').innerText()).includes('雷伊'));await shot('party');
  await click('[data-do=store] >> nth=2');await click('[data-do=tab][data-id="1"]');assert((await $('#results').innerText()).includes('雷伊'));
  await click(act('withdraw'));await click('[data-do=tab][data-id="0"]');await saveCount(4);
  await nav('items');await click('[data-do=tab][data-id="1"]');await $('#lookup').fill('300001');await click('[data-do=item][data-id="300001"]');
  await $('dialog [name=mode]').selectOption('0');await $('dialog [name=count]').fill('64');await modal();await saveCount(5);
  await nav('base');await noOverflow('base');await shot('base');
  await $('#lookup').fill('500502');await click('[data-do=place][data-id="500502"]');
  await $('#roomPicker svg').click({position:{x:115,y:124}});await shot('placement');await modal();await saveCount(6);
  assert((await $('.decorRows').innerText()).includes('精灵恢复仓'));
  await click('[data-do=reposition][data-id="2"]');await $('dialog [name=x]').fill('622');await modal();await saveCount(7);
  assert((await $('.decorRows').innerText()).includes('622'));
  await click('[data-do=collect][data-id="2"]');await saveCount(8);
  assert(!(await $('.decorRows').innerText()).includes('精灵恢复仓'));
  for(let n=7;n>=5;n--){await click(act('undo'));await saveCount(n)}
  await click('[data-do=tab][data-id="1"]');await $('#category').selectOption('头部');
  await $('#lookup').fill('潜水帽');await click('[data-do=baseGive][data-id="100024"]');await saveCount(6);
  await click('[data-do=wear][data-id="100024"]');await saveCount(7);await shot('outfit');
  assert((await $('.wornGrid').innerText()).includes('潜水帽'));assert(!(await $('.wornGrid').innerText()).includes('新手帽'));
  await click('.wornGrid [data-do=takeoff]');await saveCount(8);
  for(let n=7;n>=5;n--){await click(act('undo'));await saveCount(n)}
  assert((await $('.wornGrid').innerText()).includes('新手帽'));
  await nav('rules');await $('[name=xp]').fill('10');await $('[name=coins]').fill('5');
  await $('[name=freeCapsule]').check();await $('[name=healAfter]').check();await $('#enemySearch').fill('皮皮');
  await click('[data-do=enemy][data-id="10"]');await $('[name=level]').fill('2');await shot('rules');await click('form[data-form=rules] button[type=submit]');await saveCount(6);
  await $('form[data-form=grass] [name=pet0]').selectOption('7');
  await $('form[data-form=grass] [name=level0]').fill('9');
  await click('form[data-form=grass] button[type=submit]');await saveCount(7);
  assert.equal(await $('[name=pet0]').inputValue(),'7');await click(act('undo'));await saveCount(6);
  await nav('atlas');await noOverflow('atlas');
  await $('#lookup').fill('荣誉兑换手册');await click('[data-do=entry][data-id=honor]');await click(act('honorList'));
  assert((await $('#results').innerText()).includes('47 项'));await shot('honor');
  await click('[data-do=honorGroup][data-id="1"]');await noOverflow('honor set');
  assert((await $('dialog').innerText()).includes('真红战盔'));await modal();await saveCount(7);
  assert(await $('[data-do=honorGroup][data-id="1"]').isDisabled());await click(act('undo'));await saveCount(6);
  await click('[data-do=honorGroup][data-id="5"]');await $('dialog [name=level]').fill('28');
  await shot('honor-pack');await modal();await saveCount(7);
  assert(await $('[data-do=honorGroup][data-id="5"]').isDisabled());await click(act('undo'));await saveCount(6);
  await $('#lookup').fill('真红腰带');await click('[data-do=entry][data-id="honor-2-2"]');
  await click(act('honorGrant'));assert.equal(await $('dialog [name=mode]').inputValue(),'1');
  await modal();await saveCount(7);await click(act('undo'));await saveCount(6);
  await $('#lookup').fill('紫晶扭蛋机');await click('[data-do=entry][data-id="honor-4-4"]');await click('dialog [data-do=baseSearch]');
  assert.equal(await $('#lookup').inputValue(),'500522');
  await nav('atlas');
  await shot('atlas');
  await click('[data-do=group][data-id="SPT 头像"]');
  assert((await $('#results').innerText()).includes('92 项'));
  await click('[data-do=page][data-id="1"]');await noOverflow('atlas page 2');
  await $('#lookup').fill('雷伊');await shot('boss-search');
  await click('[data-do=entry][data-id="spt-70"]');await $('dialog summary').click();
  assert((await $('dialog').innerText()).includes('sptavatar/70.swf'));await shot('boss-info');
  await click('dialog [data-do=practice]');await $('dialog [name=level]').fill('35');
  await modal();await saveCount(7);
  await nav('rules');assert.equal(await $('[name=opponent]').inputValue(),'70');
  assert.equal(await $('[name=xp]').inputValue(),'10');assert.equal(await $('[name=level]').inputValue(),'35');
  await click(act('undo'));await saveCount(6);
  await nav('atlas');await $('#lookup').fill('没有这个内容');await $('text=没有匹配的内容').waitFor();
  await click('#results [data-do=atlasClear]');await $('#category').selectOption('剧情任务');await $('#lookup').fill('534');
  await click('[data-do=entry][data-id="task-534"]');await click(act('changeTask'));
  await $('dialog [name=status]').selectOption('1');await modal();await saveCount(7);
  assert((await $('#results').innerText()).includes('进行中'));await click(act('undo'));await saveCount(6);
  await click(act('atlasClear'));await $('#atlasState').selectOption('仅见资源');
  await $('#lookup').fill('魔法派对');await click('[data-do=entry][data-id=magic]');await $('dialog summary').click();
  await noOverflow('event paths');await shot('event-info');await page.keyboard.press('Escape');
  await $('[name=atlasActions]').check();assert((await $('#results').innerText()).includes('没有匹配'));
  await click(act('atlasClear'));await $('#lookup').fill('胶囊');await click('[data-do=entry][data-id=catch]');
  await click(act('atlasItems'));assert.equal(await $('#lookup').inputValue(),'胶囊');
  assert((await $('#results').innerText()).includes('普通精灵胶囊'));
  await nav('world');await noOverflow('world');await nav('saves');await noOverflow('backup');
  await click(act('backupInfo'));assert((await $('dialog').innerText()).includes('Orbit'));await page.keyboard.press('Escape');
  await page.setViewportSize({width:390,height:844});
  for(const id of ['home','give','party','profile','items','base','rules','world','saves','atlas']){
   await nav(id);await noOverflow('mobile '+id);if(['home','items'].includes(id))await shot('mobile-'+id);
   if(id==='base'){await shot('mobile-base');await click('[data-do=reposition]');await noOverflow('mobile placement');await page.keyboard.press('Escape');await click('[data-do=tab][data-id="1"]');await noOverflow('mobile wardrobe')}
   if(id==='give'){await $('#lookup').fill('70');await click('[data-do=species][data-id="70"]');await noOverflow('mobile species');await shot('mobile-species');await click('dialog [data-do=give]');await noOverflow('mobile-edit');await page.keyboard.press('Escape')}
   if(id==='atlas'){await shot('mobile-atlas');await click('[data-do=entry][data-id=magic]');await $('dialog summary').click();await noOverflow('mobile event');await page.keyboard.press('Escape')}
  }
  await page.setViewportSize({width:1400,height:920});await nav('home');await page.keyboard.press('Control+s');await $('dialog').waitFor();await shot('preview');await noOverflow('review');
  if(process.argv.includes('--commit')){
   await modal();assert(await $('#review').isDisabled());await click('#refresh');await idle();
   assert((await $('#main').innerText()).includes('1,200,000'));assert((await $('#main').innerText()).includes('雷伊'));
   await shot('written');console.log('[ok] QA commit backed up and re-read through the interface')
  }else{await click(act('cancel'));await click('#review');await click(act('discard'));await modal();assert(await $('#review').isDisabled())}
  assert.deepEqual(bad,[]);console.log('[ok] GM panels, add/edit/undo, EV validation, warehouse, items, rules, grass, catalogue, SPT practice, task state, backups, desktop/mobile, keyboard, no script errors');
 }catch(error){
  if(page){console.log('Errors:',bad);console.log((await page.locator('body').innerText().catch(()=>'' )).slice(-570));await page.screenshot({path:path.join(output,'gm-error.png')}).catch(()=>{})}
  console.error(error.message);process.exitCode=1;
 }finally{
  if(page)await page.evaluate(async()=>{try {await api('close')}catch{}}).catch(()=>{});
  if(browser)await browser.close();if(qa.exitCode===null)qa.kill()
 }
})()
