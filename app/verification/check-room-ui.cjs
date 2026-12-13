'use strict';
const path=require('node:path'),assert=require('node:assert/strict'),fs=require('node:fs');
const {spawn}=require('node:child_process'),readline=require('node:readline');
const {chromium}=require(path.join(process.env.USERPROFILE,'.codex/node_modules/playwright-core'));
const service=process.argv.includes('--server');
const native=process.argv.includes('--native');
const qa=spawn('python',['-I','-B','-u','-X','utf8',path.join(__dirname,'room-qa.py'),...(service?['--server']:[]),...(native?['--native']:[])],{cwd:path.resolve(__dirname,'..'),windowsHide:true,stdio:['pipe','pipe','pipe']});
const lines=readline.createInterface({input:qa.stdout})[Symbol.asyncIterator]();
const err=[];qa.stderr.on('data',b=>err.push(b.toString().slice(-280)));
qa.stdin.on('error',()=>{});
qa.on('exit',(code,signal)=>{if(code!==0)console.error('integration fixture exited:',code,signal||'')});
const cmd=m=>qa.stdin.write(JSON.stringify(m)+'\n');
async function next(){const n=await lines.next();if(n.done)throw Error('fixture stopped: '+err.join('').slice(-440));return JSON.parse(n.value)}
const active=new Set();
async function wait(p,fn,arg,timeout=17000){await p.waitForFunction(fn,arg,{timeout})}
async function both(a,b,fn,arg,t){await Promise.all([wait(a,fn,arg,t),wait(b,fn,arg,t)])}
const text=async p=>JSON.parse(await p.evaluate(()=>window.render_game_to_text()));
const pause=ms=>new Promise(resolve=>setTimeout(resolve,ms));
async function live(a,b,mode,faults){
    const click=(i,x,y)=>cmd({op:'click',i,x,y});
    const dump=async()=>{cmd({op:'dump'});return (await next()).clients};
    click(0,354,408);click(1,711,365);
    await pause(2600);
    await a.fill('#message','飞船见！');await a.press('#message','Enter');
    await b.getByText('飞船见！',{exact:false}).first().waitFor({timeout:12000});
    await b.fill('#message','我到了！');await b.click('#send');
    await a.getByText('我到了！',{exact:false}).first().waitFor({timeout:12000});
    await pause(750);
    const map=await dump();
    assert(map.every(c=>c.same&&c.map===1&&c.events.includes('walk')&&c.events.includes('say')&&!c.errors));
    cmd({op:'capture'});
    console.log('[ok] physical clients: independent map clicks, remote chat in both directions');
    await a.click('#invite');await wait(b,()=>document.querySelector('#invite').dataset.action==='accept');
    await b.click('#invite');await both(a,b,()=>JSON.parse(window.render_game_to_text()).phase==='turn',null,65000);
    console.log('[ok] both clients acknowledged native battle loading');
    await pause(6800);
    let n=0;
    while(n<20){
        const [x,y]=await Promise.all([text(a),text(b)]);
        if(x.phase==='idle')break;
        assert.equal(x.me,y.foe);assert.equal(x.foe,y.me);assert.equal(x.round,y.round);
        if(n===0){
            // Loading acknowledgement precedes the pet reveal / buttons. Do not
            // assume a fixed rendering rate on a machine running two Wine clients.
            for(let i=0;i<6;i++){
                if(i===2)cmd({op:'capture'});
                click(0,564,558);
                try{await wait(a,()=>document.querySelectorAll('#moves button:enabled').length===0,null,3200);break}
                catch(e){if(i===5){console.log('native timing',await dump());throw e}}
            }
        }
        else await a.locator('#moves button:enabled').first().click();
        await wait(a,()=>document.querySelectorAll('#moves button:enabled').length===0,null,13000);
        assert.equal((await text(b)).round,x.round);
        await b.locator('#moves button:enabled').first().click();
        await both(a,b,n=>{const t=JSON.parse(window.render_game_to_text());return t.round>n||t.phase==='idle'},x.round,22000);
        n++;console.log('[ok] round',n);
        await pause(4300);
    }
    const final=await dump();
    assert(final.every(c=>c.phase==='idle'&&!c.errors&&c.same&&c.types.includes('turn')));
    assert.deepEqual(final.map(c=>c.result).sort(),['切磋胜利','切磋落败'].sort());
    assert(final[0].cmd.includes('2405'),'native selection was not received');
    for(const i of [0,1])click(i,573,433);
    await pause(3000);
    const back=await dump();
    assert(back.every(c=>c.up&&c.phase==='idle'&&c.cmd.includes('2003')&&c.map===1&&!c.errors));
    await b.click('#leave');await both(a,b,()=>JSON.parse(window.render_game_to_text()).room==='off');
    assert.deepEqual(faults,[]);
    const result={mode,nativeClients:2,temporaryRoles:2,independentBrowsers:2,independentBackends:2,
        sameComputer:true,externalWAN:false,walk:true,chatBothWays:true,nativeSkillClick:true,roomSkillClick:true,
        turns:n,matchedRoundHP:true,results:final.map(c=>c.result),returnedToMap:true,disconnected:true,errors:0};
    fs.writeFileSync(path.join(__dirname,'audit','native-'+mode+'.json'),JSON.stringify(result,null,2)+'\n');
    console.log('[ok] full original-client path',JSON.stringify(result));
}
async function connect(a,b,mode,info){
    if(mode==='manual')await Promise.all([a.click('#manual'),b.click('#manual')]);
    if(mode==='server'){
        for(const p of [a,b]){
            await p.click('#server');await p.fill('#serviceURL','');await p.click('#host');
            assert.match(await p.innerText('#hint'),/房间服地址/);
            await p.fill('#serviceURL',info.service);
            await p.setViewportSize({width:340,height:930});
            assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),'server form overflow');
            await p.setViewportSize({width:1250,height:910});
        }
        await a.fill('#createKey',info.createKey);
    }
    await a.click('#host');await wait(a,()=>document.querySelector('#giveCode').value.length>10||document.querySelector('#hint').classList.contains('bad'),null,27000);
    const code=await a.inputValue('#giveCode');
    if(!code)throw Error('pairing host: '+(await a.innerText('#hint')));
    if(mode==='server'){
        assert.match(code,/^Z7YS-(?:[A-F0-9]{4}-){5}[A-F0-9]{4}$/);
        assert.equal(await a.inputValue('#createKey'),'');
        assert.equal(await b.inputValue('#createKey'),'');
    }
    await b.fill('#input',code);await b.click('#join');
    if(mode==='manual'){
        await wait(b,()=>document.querySelector('#giveCode').value.length>10,null,18000);
        await a.fill('#answer',await b.inputValue('#giveCode'));await a.click('#finish');
    }
    await both(a,b,()=>JSON.parse(window.render_game_to_text()).same===true,null,45000);
}
(async()=>{
    const mode=service?'server':process.argv.includes('--short')?'short':'manual';
    const browsers=[],pages=[],faults=[];let result;
    try{
        const info=await next(),urls=info.urls;
        for(const u of urls){
            const browser=await chromium.launch({headless:true});
            browsers.push(browser);
            const p=await browser.newPage({viewport:{width:1250,height:910}});pages.push(p);
            p.on('pageerror',e=>faults.push(String(e.message).slice(0,150)));
            p.on('console',m=>{if(m.type()==='error'&&!/favicon|status of 404/i.test(m.text()))faults.push(m.text().replace(/https?:\/\/\S+/g,'[url]').slice(0,135))});
            await p.goto(u,{waitUntil:'domcontentloaded'});
            if(!native)await wait(p,()=>JSON.parse(window.render_game_to_text()).map===1);
            for(const width of [340,390,1250]){
                await p.setViewportSize({width,height:910});
                assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),'lobby overflow '+width);
            }
        }
        const [a,b]=pages;
        if(native){
            console.log('Waiting for two isolated original clients to sign up and enter the ship…');
            cmd({op:'wait'});assert.equal((await next()).ready,true,'native signup');
            await both(a,b,()=>JSON.parse(window.render_game_to_text()).map===1);
        }
        await connect(a,b,mode,info);
        console.log('[ok] '+mode+(service?' local room service':' WebRTC channel')+', isolated browsers and Luvit processes');
        if(native){await live(a,b,mode,faults);return}
        cmd({op:'walk',i:0,x:487,y:250});cmd({op:'walk',i:1,x:315,y:280});
        await a.fill('#message','你好，一起出发！');await a.press('#message','Enter');
        await b.getByText('你好，一起出发！',{exact:false}).first().waitFor({timeout:8000});
        await b.fill('#message','收到，先切磋一下');await b.click('#send');
        await a.getByText('收到，先切磋一下',{exact:false}).first().waitFor({timeout:8000});
        cmd({op:'dump'});const first=await next();
        assert(first.clients[1].packets.some(x=>x.cmd===2101&&x.x===487&&x.y===250));
        assert(first.clients[0].packets.some(x=>x.cmd===2101&&x.x===315&&x.y===280));
        assert(first.clients.every(c=>c.packets.some(x=>x.cmd===2102&&x.actor===710000002)));
        cmd({op:'enter',i:1,map:10});await both(a,b,()=>!JSON.parse(window.render_game_to_text()).same);
        assert(await a.locator('#invite').isDisabled());assert(await b.locator('#message').isDisabled());
        cmd({op:'enter',i:0,map:10});await both(a,b,()=>JSON.parse(window.render_game_to_text()).same);
        console.log('[ok] map change, walk, native peer packets, chat and controls');
        await a.click('#invite');await wait(b,()=>document.querySelector('#invite').dataset.action==='accept');
        await b.click('#invite');await both(a,b,()=>JSON.parse(window.render_game_to_text()).phase==='loading');
        cmd({op:'ready'});await both(a,b,()=>JSON.parse(window.render_game_to_text()).phase==='turn');
        for(const width of [340,390,1250]){
            await b.setViewportSize({width,height:910});
            assert(await b.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),'turn overflow '+width);
        }
        assert(await b.locator('#moves button').count()>=2);
        const hasPhoto=await a.evaluate(()=>[...document.querySelectorAll('.avatar')].every(x=>x.style.backgroundImage.includes('/icons/pets-')));
        assert(hasPhoto,'pet icons');
        if(service){
            await a.screenshot({path:path.join(__dirname,'audit','room-turn.png'),fullPage:true});
            assert(!(await a.evaluate(()=>JSON.stringify({...sessionStorage,...localStorage}))).includes(info.createKey));
        }
        let n=0;
        for(;n<40;){
            const x=await text(a),y=await text(b);
            if(x.phase==='idle')break;
            assert.equal(x.me,y.foe);assert.equal(x.foe,y.me);assert.equal(x.round,y.round);
            await a.click('[data-skill="10001"]');await wait(a,()=>document.querySelectorAll('#moves button:enabled').length===0);
            assert.equal((await text(b)).round,x.round);
            await b.click('[data-skill="10006"]');
            await both(a,b,n=>{const t=JSON.parse(window.render_game_to_text());return t.round>n||t.phase==='idle'},x.round);
            n++;
        }
        const xx=await text(a),yy=await text(b);assert.deepEqual([xx.result,yy.result].sort(),['切磋胜利','切磋落败'].sort());
        cmd({op:'dump'});const clients=(await next()).clients;
        assert(clients.every(c=>c.packets.some(x=>x.cmd===2506)&&c.packets.filter(x=>x.cmd===2505).length===n));
        assert(clients[0].packets.find(x=>x.cmd===2506).win!==clients[1].packets.find(x=>x.cmd===2506).win);
        await b.click('#leave');await both(a,b,()=>JSON.parse(window.render_game_to_text()).room==='off');
        if(service){
            await connect(a,b,mode,info);
            await b.click('#invite');await wait(a,()=>document.querySelector('#invite').dataset.action==='accept');
            await a.click('#decline');await both(a,b,()=>JSON.parse(window.render_game_to_text()).phase==='idle');
            await a.click('#leave');await both(a,b,()=>JSON.parse(window.render_game_to_text()).room==='off');
            console.log('[ok] second room after release + reversed invitation, decline and host exit');
        }
        assert.deepEqual(faults,[]);
        result={mode,separateBrowsers:2,separateBackends:2,maps:[1,10],chat:true,bidirectionalWalk:true,rounds:n,sameResult:true,leave:true,widths:[340,390,1250],errors:0};
        if(service)Object.assign(result,{transport:'loopback HTTP',newRoom:true,reverseDecline:true});
        fs.writeFileSync(path.join(__dirname,'audit','room-'+mode+'.json'),JSON.stringify(result,null,2)+'\n');
        console.log('[ok] dual-player battle and leave',JSON.stringify(result));
    }catch(e){
        for(const p of pages){
            try{console.log('state',await text(p),await p.innerText('#hint'),await p.innerText('#status'))}catch{}
        }
        console.log('browser faults',faults.slice(-4),'fixture',qa.exitCode,qa.signalCode);
        for(const line of err.join('').split(/\r?\n/))if(/^(?:RuntimeError|AssertionError|TypeError|TimeoutError|ValueError|NameError|Fatal Python error|BrokenPipeError):/.test(line))console.log(line.slice(0,180));
        throw e
    }finally{
        for(const b of browsers)await b.close().catch(()=>{});
        if(qa.exitCode===null){cmd({op:'done'});qa.stdin.end()}
    }
})().catch(e=>{console.error(e.message.replace(/http\S+/g,'[url]').slice(0,430));process.exitCode=1});
