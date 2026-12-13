'use strict';
(() => {
const $=id=>document.getElementById(id);
const key=location.hash.slice(1);
if(key)sessionStorage.setItem('z7y-key',key);
history.replaceState(null,'',location.pathname);
const secret=key||sessionStorage.getItem('z7y-key');
const hex=n=>Array.from(crypto.getRandomValues(new Uint8Array(n)),b=>b.toString(16).padStart(2,'0')).join('');
const tab=hex(12), enc=new TextEncoder();
let state={},serial=0,manual=false,room='off',session=null,done=false,mode='easy',toastId=0,maps=new Map();
const names={1:'飞船',8:'机械室',10:'克洛斯星草原',17:'火山星深处',22:'海洋星海底',336:'模拟室'};
function hint(s,bad=false){$('hint').textContent=s;$('hint').classList.toggle('bad',bad)}
function toast(s){$('toast').textContent=s;$('toast').hidden=false;clearTimeout(toastId);toastId=setTimeout(()=>$('toast').hidden=true,3600)}
function net(s,kind=''){$('network').textContent=s;$('network').className='indicator '+kind}
function line(who,text,cls=''){
    const log=$('messages'),p=document.createElement('p');
    if(log.querySelector('.muted'))log.replaceChildren();
    if(who){const b=document.createElement('b');b.textContent=who;p.append(b)}
    p.append(document.createTextNode(text));p.className=cls;log.append(p);
    while(log.childElementCount>120)log.firstChild.remove();
    log.scrollTop=log.scrollHeight;
}
async function rpc(o,keepalive=false){
    const r=await fetch('/rpc',{method:'POST',cache:'no-store',headers:{'Content-Type':'application/json'},keepalive,
        body:JSON.stringify({...o,key:secret,tab})});
    if(!r.ok)throw Error('本地游戏未接受此操作，请检查当前状态。');
    return r.json();
}
let chain=Promise.resolve();
function send(o){const op=chain.then(()=>rpc(o));chain=op.catch(()=>{});return op}
function route(m){
    if(m.t==='state'){state=m;render()}
    else if(m.t==='chat')line(m.who==='me'?'我':state.other||'好友',m.text,m.who==='me'?'own':'other');
    else if(m.t==='notice')toast(m.text);
    else if(m.t==='turn')line('第 '+m.n+' 回合','我方剩余 '+m.hp+' HP，好友剩余 '+m.enemy+' HP。','turn');
}
async function poll(){
    let failed=0;
    while(!done){
        try{
            const a=await rpc({op:'poll',since:serial});if(a.closed)break;
            failed=0;serial=a.serial;room=a.room;
            if(room==='other'&&session)session.fail('已有房间，请在原标签页离开后重试。');
            for(const [t,m] of a.events){
                if(t==='peer'){if(session?.joined)session.forward(m)}
                else route(m);
            }
            if(a.state)state=a.state;
            render();
            if(!serial)await new Promise(r=>setTimeout(r,300));
        }catch(e){
            if(++failed>3)break;
            await new Promise(r=>setTimeout(r,1000));
        }
    }
    if(done)return;
    done=true;session?.close(false);net('游戏已关闭');$('setup').hidden=true;
    $('status').textContent='无法连接本机游戏';$('note').textContent='请从启动器开始游戏，进入地图后按 F6 重新打开房间。';
    for(const e of document.querySelectorAll('button,input,textarea'))e.disabled=true;
}
function avatar(el,id){
    const g=maps.get(id);
    if(!g){el.removeAttribute('style');return}
    el.style.backgroundImage='url(/icons/'+g.file+')';
    el.style.backgroundSize=g.cols*56+'px '+g.rows*56+'px';
    el.style.backgroundPosition=(-56*g.x)+'px '+(-56*g.y)+'px';
}
function player(id,nick,map,pet){
    const el=$(id), mine=id==='me';
    el.querySelector('h3').textContent=nick||(mine?'等待进图':'等待好友');
    el.querySelector('.where').textContent=map?((names[map]||'公共地图')+' · '+map):(mine?'进入公共地图后可见':'等待进入公共地图');
    el.querySelector('.pet').textContent=pet?pet.name+' Lv.'+pet.level+'　'+pet.hp+'/'+pet.max+' HP':'';
    avatar(el.querySelector('.avatar'),pet?.id);
    const hp=el.querySelector('.hp');hp.hidden=!pet;
    if(pet)hp.firstElementChild.style.width=Math.max(0,Math.min(100,pet.hp/Math.max(1,pet.max)*100))+'%';
}
let previous='',lastMoves='';
function render(){
    if(done)return;
    const playing=room!=='off',same=playing&&state.same, phase=state.phase||'idle';
    $('setup').hidden=playing;
    $('leave').hidden=room!=='mine';
    if(playing)net(room==='other'?'联机中 · 副页':session?.retrying?'正在重连':session?.worker?'自建服 · 已连接':'已连接',session?.retrying?'wait':'live');
    else if(!session)net('未连接');
    player('me',state.nick,state.map,state.me);player('foe',state.other,state.otherMap,state.foe);
    const ctl=$('invite');ctl.disabled=!same;ctl.textContent='发起切磋';ctl.dataset.action='invite';$('decline').hidden=true;
    let status='尚未连接',note='创建或加入房间后，可继续在原游戏里走动。';
    if(playing&&!same){status='等待同地图会合';note='两人都进入飞船（地图 1）或同一张公共地图。基地、教程不互通。'}
    if(same){status=state.result||'已在同一张地图';note='在游戏里移动，或在下方输入中文消息。'}
    if(same&&phase==='sent'){status='已邀请好友切磋';note='等待好友确认。';ctl.textContent='取消邀请';ctl.dataset.action='cancel'}
    if(same&&phase==='invited'){status=(state.other||'好友')+' 邀请你切磋';note='确认后进入游戏战斗画面。';ctl.textContent='接受切磋';ctl.dataset.action='accept';$('decline').hidden=false}
    const active=same&&['turn','loading'].includes(phase);
    if(active){
        ctl.textContent='认输';ctl.dataset.action='quit';
        status=phase==='loading'?'等待双方载入战斗':'第 '+state.round+' 回合 · '+(state.locked?'已选招，等待好友':'请选择招式');
        note=phase==='loading'?'请切回原游戏，等待两边自动载入。':'可在游戏窗口或这里选招，先选的一方需等待另一方。';
    }
    if(room==='other')note='这里也可以聊天和切磋。请勿关闭最初连接的标签页。';
    if(phase==='invited'&&previous!=='invited')document.title='收到切磋邀请 · 好友房间';
    if(phase!=='invited')document.title='好友房间 · z7y';
    previous=phase;$('status').textContent=status;$('note').textContent=note;
    $('message').disabled=$('send').disabled=!same;
    const moves=$('moves'), choices=phase==='turn'&&active?state.me?.moves||[]:[];
    const signature=JSON.stringify([choices,state.locked,state.round]);
    if(lastMoves!==signature){
        lastMoves=signature;moves.replaceChildren();moves.hidden=!choices.length;
        for(const m of choices){
            const b=document.createElement('button'),extra=document.createElement('small');
            b.type='button';b.textContent=m.name;extra.textContent='威力 '+m.power+' · PP '+m.pp;b.append(extra);
            b.disabled=state.locked||!m.pp;b.dataset.skill=String(m.id);
            const round=state.round;
            b.onclick=()=>{for(const e of moves.children)e.disabled=true;send({op:'skill',skill:m.id,n:round}).catch(()=>{lastMoves='';render();toast('未成功选招，请重试。')})};
            moves.append(b)
        }
    }
}
$('invite').onclick=()=>{
    let op=$('invite').dataset.action;
    if(op==='quit'){if(!confirm('要认输并结束这场切磋吗？不会影响本机进度。'))return;op='cancel'}
    send({op}).catch(e=>toast(e.message))
};
$('decline').onclick=()=>send({op:'decline'}).catch(e=>toast(e.message));
$('say').onsubmit=async e=>{
    e.preventDefault();const msg=$('message'),text=msg.value.trim();
    if(!text||!state.same)return;
    if(enc.encode(text).length>120||/[\0-\x1f\x7f<>]/.test(text))return toast('消息最多 40 个汉字或 120 字节，请勿输入尖括号。');
    try{await send({op:'chat',text});if(msg.value.trim()===text)msg.value='';msg.focus()}catch(e){toast(e.message)}
};
fetch('/pets.json').then(r=>r.json()).then(rows=>{for(const g of rows)g.ids.forEach((n,i)=>maps.set(n,{...g,x:i%g.cols,y:Math.floor(i/g.cols)}));render()}).catch(()=>{});
function ice(){
    const servers=[{urls:'stun:stun.cloudflare.com:3478'}];
    const turn=$('turn').value.trim();
    if(turn){
        if(!/^turns?:[a-z0-9.-]+:\d{1,5}(\?transport=(tcp|udp))?$/i.test(turn)||!$('turnUser').value||!$('turnPass').value)
            throw Error('请检查中继地址、用户名和临时密码。');
        servers.push({urls:turn,username:$('turnUser').value,credential:$('turnPass').value})
    }
    return {iceServers:servers}
}
const bytesToHex=a=>Array.from(new Uint8Array(a),b=>b.toString(16).padStart(2,'0')).join('');
async function digest(s){return bytesToHex(await crypto.subtle.digest('SHA-256',enc.encode(s)))}
async function proof(pass,n,side){
    const key=await crypto.subtle.importKey('raw',enc.encode(pass),{name:'HMAC',hash:'SHA-256'},false,['sign']);
    return bytesToHex(await crypto.subtle.sign('HMAC',key,enc.encode('z7y/1:'+n+':'+side)));
}
function b64(buf){return btoa(String.fromCharCode(...buf)).replace(/\+/g,'-').replace(/\//g,'_').replace(/=+$/,'')}
async function compress(v){
    const stream=new Blob([JSON.stringify(v)]).stream().pipeThrough(new CompressionStream('gzip'));
    return 'Z7Y1.'+b64(new Uint8Array(await new Response(stream).arrayBuffer()));
}
async function unpack(s,type){
    const txt=s.replace(/\s/g,'');
    if(!/^Z7Y1\.[\w-]{20,17700}$/.test(txt))throw Error('邀请格式不对，请完整复制整段文字。');
    const raw=Uint8Array.from(atob(txt.slice(5).replace(/-/g,'+').replace(/_/g,'/')),c=>c.charCodeAt(0));
    const reader=new Blob([raw]).stream().pipeThrough(new DecompressionStream('gzip')).getReader();
    let len=0,parts=[];
    for(;;){
        const {value,done}=await reader.read();if(done)break;
        if((len+=value.length)>24576){await reader.cancel();throw Error('邀请过长。')}
        parts.push(value)
    }
    const obj=JSON.parse(await new Blob(parts).text());
    if(obj?.type!==type||typeof obj.sdp!=='string'||(obj.sdp.match(/^m=/gm)||[]).length!==1||
        !/^m=application /m.test(obj.sdp)||!/^a=fingerprint:sha-256 /mi.test(obj.sdp)||!Number.isFinite(obj.until)||
        obj.until<Date.now()||obj.until>Date.now()+1200000)throw Error('这段邀请已失效或不符合双人房间格式，请重新创建。');
    return obj
}
async function description(pc,desc){
    await pc.setLocalDescription(desc);
    if(pc.iceGatheringState!=='complete')await new Promise(resolve=>{
        const cb=()=>{if(pc.iceGatheringState==='complete')finish()};
        function finish(){clearTimeout(timer);pc.removeEventListener('icegatheringstatechange',cb);resolve()}
        const timer=setTimeout(finish,5500);pc.addEventListener('icegatheringstatechange',cb)
    });
    return {type:desc.type,sdp:pc.localDescription.sdp,until:Date.now()+600000}
}
function showCode(code,title,expects=false){
    $('offerButtons').hidden=true;$('exchange').hidden=false;$('giveCode').value=code;
    $('giveCode').rows=manual?3:1;$('giveLabel').textContent=title;$('answerWrap').hidden=!expects;
}
function busy(on){
    $('reset').hidden=!on;
    for(const id of ['easy','manual','server','join','host','serviceURL','createKey','input','turn','turnUser','turnPass'])$(id).disabled=on;
    if(!on){$('giveCode').value='';$('answer').value='';$('answerWrap').hidden=$('exchange').hidden=true;$('offerButtons').hidden=false}
}
function toggle(next){
    if(session||mode===next)return;
    mode=next;manual=next==='manual';const server=next==='server';
    for(const id of ['easy','manual','server'])$(id).setAttribute('aria-pressed',String(id===next));
    $('serviceBox').hidden=$('keyBox').hidden=!server;$('advanced').hidden=server;$('createKey').value='';
    $('hostExplain').textContent=manual?'发送邀请，收到朋友的回执后确认。':server?'只分享房间码，不要分享创建口令。':'生成一次性房间码，私发给一位好友。';
    $('host').textContent=manual?'生成邀请':'创建房间';$('join').textContent=manual?'生成回执':'加入';
    $('joinExplain').textContent=manual?'粘贴房主的完整邀请':server?'自建服房间码 · 加入无需口令':'朋友发来的房间码';
    $('input').placeholder=manual?'Z7Y1.…':server?'Z7YS-…':'Z7Y-…';$('input').rows=manual?2:1;$('input').value='';hint('')
}
for(const id of ['easy','manual','server'])$(id).onclick=()=>toggle(id);
$('copy').onclick=async()=>{
    try{await navigator.clipboard.writeText($('giveCode').value);toast('已复制，私发给你信任的朋友。')}
    catch{$('giveCode').focus();$('giveCode').select();toast('已选中，请按 Ctrl+C 复制。')}
};
class Session{
    constructor(side){
        this.side=side;this.cfg=mode==='server'?null:ice();this.n=hex(16);this.queue=[];this.inbox=Promise.resolve();this.joined=false;
        this.timer=setTimeout(()=>this.fail('邀请已过期，重新创建即可。'),600000);
        busy(true);net('正在连接','wait')
    }
    fail(msg){
        if(this.closed)return;
        const was=this.joined;this.close(true);
        hint(msg,true);if(was){toast(msg);line('房间',msg,'turn')}
    }
    close(tell){
        if(this.closed)return;
        this.closed=true;clearTimeout(this.timer);clearTimeout(this.negotiating);
        if(tell&&this.joined)send({op:'disconnect'}).catch(()=>{});
        this.channel?.close();this.pc?.close();this.peer?.destroy();
        if(this.worker){
            const w=this.worker;
            w.postMessage({op:'close'});setTimeout(()=>w.terminate(),3000)
        }
        if(this===session){session=null;room='off';busy(false);render();net('未连接')}
    }
    timeout(ms=36000){
        clearTimeout(this.negotiating);
        this.negotiating=setTimeout(()=>this.fail(manual?'未能连通。请重试或使用可用的 TURN 中继。':'未能完成配对。可换「互发邀请」或使用可用的 TURN 中继。'),ms)
    }
    ready(){
        if(!this.joined||!this.remote||this.closed)return;
        clearTimeout(this.timer);clearTimeout(this.negotiating);
        room='mine';$('input').value='';$('giveCode').value='';$('answer').value='';net('已连接','live');render();
        for(const m of this.queue)this.write({v:'game',data:m});
        this.queue.length=0;
        line('房间','双方已连接。请保持此标签页打开。','turn')
    }
    forward(m){if(this.remote&&this.joined)this.write({v:'game',data:m});else if(this.queue.length<100)this.queue.push(m)}
    service(input){
        hint('正在连接自建房间服…');
        const w=this.worker=new Worker('/service.js');
        this.write=m=>{if(!this.closed)w.postMessage({op:'send',data:m.data})};
        w.onerror=()=>this.fail('房间服连接失败，请检查浏览器和服务器地址。');
        w.onmessage=({data:{type,data}})=>{
            if(type==='done'){w.terminate();return}
            if(this.closed)return;
            if(type==='error')return this.fail(data);
            if(type==='code'){
                showCode(data,'自建服房间码 · 10 分钟内有效');
                hint('请把房间服地址和房间码私发给朋友，保留本页。');net('等待好友','wait');return
            }
            if(type==='retry'||type==='resumed'){
                this.retrying=type==='retry';render();
                if(this.retrying)toast('连接暂时中断，正在重试…');
                return
            }
            this.inbox=this.inbox.then(async()=>{
                if(this.closed)return;
                if(type==='paired'){
                    this.joined=true;
                    const r=await send({op:'join',side:this.side});
                    if(!r.ok)return this.fail('已有房间，请在原标签页离开后重试。');
                    this.remote=true;this.ready();return
                }
                if(type!=='events'||!this.remote)throw Error();
                for(const [n,m] of data){
                    if(this.closed)return;
                    await send({op:'peer',data:m});
                }
                if(!this.closed)w.postMessage({op:'ack',n:data.at(-1)[0]});
            }).catch(()=>this.fail('房间同步异常，已返回单人模式。'))
        };
        w.postMessage({op:'start',side:this.side,url:$('serviceURL').value,input,
            createKey:this.side===1?$('createKey').value:''});
        $('createKey').value='';
    }
    attach(ch,raw=false){
        if(this.channel||this.closed){ch.close();return}
        this.channel=ch;
        const handle=(n,fn)=>raw?ch.addEventListener(n,fn):ch.on(n,fn);
        this.write=m=>{
            if(this.closed)return;
            try{ch.send(JSON.stringify(m))}catch{this.fail('连接已中断，请重新创建房间。')}
        };
        const onopen=()=>{
            if(this.opened||this.closed)return;
            this.opened=true;this.timeout(20000);this.write({v:'hello',n:this.n,side:this.side})
        };
        handle('open',onopen);
        handle(raw?'message':'data',e=>{
            const val=raw?e.data:e;
            if(typeof val!=='string'||val.length>1800)return this.fail('收到无效的房间数据，已断开。');
            this.inbox=this.inbox.then(()=>this.receive(JSON.parse(val))).catch(()=>this.fail('房间校验失败，请重新配对。'));
        });
        handle('close',()=>this.fail('好友已离开或网络中断，已回到单人模式。'));
        handle('error',()=>this.fail('连接异常，请重新创建房间。'));
        if(raw?ch.readyState==='open':ch.open)onopen();
    }
    async receive(m){
        if(this.closed)return;
        if(m.v==='hello'&&!this.answered&&m.side===3-this.side&&/^[0-9a-f]{32}$/.test(m.n)){
            this.answered=true;this.write({v:'auth',sig:await proof(this.code,m.n,this.side)});return
        }
        if(m.v==='auth'&&this.answered&&!this.joined){
            if(await proof(this.code,this.n,3-this.side)!==m.sig)throw Error();
            this.joined=true;
            const r=await send({op:'join',side:this.side});
            if(!r.ok)return this.fail('已有房间，请在原标签页离开后重试。');
            this.write({v:'ok'});this.ready();return
        }
        if(m.v==='ok'&&this.joined&&!this.remote){this.remote=true;this.ready();return}
        if(m.v==='game'&&this.joined&&this.remote){await send({op:'peer',data:m.data});return}
        throw Error()
    }
    async short(input){
        this.code=this.side===1?hex(12):input.trim().toLowerCase().replace(/^z7y[-\s]*/,'').replace(/[\s-]/g,'');
        if(!/^[a-f0-9]{24}$/.test(this.code))throw Error('请输入完整的 Z7Y 房间码。');
        const id='z7y-'+(await digest('find:'+this.code)).slice(0,32);
        if(this.closed)return;
        this.timeout(18000);hint('正在联系配对服务…');
        const opts={host:'0.peerjs.com',port:443,path:'/',secure:true,debug:0,config:this.cfg};
        const peer=this.peer=new Peer(this.side===1?id:'z7y-guest-'+hex(16),opts);
        peer.on('open',()=>{
            if(this.closed)return;
            clearTimeout(this.negotiating);
            if(this.side===1){
                showCode('Z7Y-'+this.code.toUpperCase().match(/.{4}/g).join('-'),'一次性房间码 · 10 分钟内有效');
                hint('等待好友粘贴房间码加入，请保持此页打开。');net('等待好友','wait')
            }else{
                this.timeout();
                this.attach(peer.connect(id,{label:'z7y-duo',reliable:true,serialization:'json'}));hint('正在与房主连接…')
            }
        });
        peer.on('connection',ch=>{if(this.channel||this.side!==1||ch.label!=='z7y-duo'||ch.serialization!=='json')ch.close();else{this.timeout();this.attach(ch)}});
        peer.on('error',e=>{
            if(this.joined&&this.remote)return;
            this.fail(e.type==='peer-unavailable'?'找不到房间，确认房间码和房主页面。':'配对服务不可用。请改用「互发邀请」。')
        })
    }
    async direct(input){
        hint('正在生成本次连接信息…');
        const pc=this.pc=new RTCPeerConnection(this.cfg);
        pc.onconnectionstatechange=()=>{
            if(['closed','failed'].includes(pc.connectionState))this.fail('直连未成功或已断开，可检查网络或选用 TURN 中继。')
        };
        if(this.side===1){
            this.code=hex(12);
            this.attach(pc.createDataChannel('z7y-duo',{ordered:true}),true);
            const offer=await description(pc,await pc.createOffer());offer.pass=this.code;
            const out=await compress(offer);if(this.closed)return;
            showCode(out,'第一步 · 把整段邀请发给好友',true);hint('让朋友选择「互发邀请」，粘贴邀请并点击「生成回执」。');net('等待回执','wait')
        }else{
            const obj=await unpack(input,'offer');if(!/^[a-f0-9]{24}$/.test(obj.pass))throw Error('无效邀请。');
            this.code=obj.pass;
            pc.ondatachannel=e=>e.channel.label==='z7y-duo'?this.attach(e.channel,true):e.channel.close();
            await pc.setRemoteDescription({type:'offer',sdp:obj.sdp});
            const ans=await description(pc,await pc.createAnswer());
            ans.ref=(await digest(this.code)).slice(0,24);
            const out=await compress(ans);if(this.closed)return;
            showCode(out,'第二步 · 把整段回执发回房主');hint('房主粘贴回执并确认后自动连接。');net('等待房主','wait')
        }
    }
    async confirm(input){
        const answer=await unpack(input,'answer');
        if(answer.ref!==(await digest(this.code)).slice(0,24))throw Error('回执与本次邀请不匹配。');
        await this.pc.setRemoteDescription({type:'answer',sdp:answer.sdp});this.timeout();
        hint('正在确认双方连接…')
    }
}
async function begin(side){
    if(session)return;
    if(mode==='server'&&!$('serviceURL').value.trim()){hint('请先填写双方约好的房间服地址。',true);$('serviceURL').focus();return}
    if(side===2&&!$('input').value.trim()){hint('请先粘贴朋友发来的内容。',true);$('input').focus();return}
    let current;
    try{
        current=session=new Session(side);
        const input=$('input').value;
        await (mode==='server'?current.service(input):manual?current.direct(input):current.short(input));
    }catch(e){
        if(current&&current!==session)return;
        current?.close(true);hint(e.name==='Error'?e.message:'无法解析邀请，请检查浏览器和粘贴内容。',true)
    }
}
$('host').onclick=()=>begin(1);$('join').onclick=()=>begin(2);
$('finish').onclick=async()=>{try{await session.confirm($('answer').value)}catch(e){hint(e.name==='Error'?e.message:'回执无效，请完整复制。',true)}};
$('reset').onclick=()=>{session?.close(true);hint('已取消。')};
$('leave').onclick=()=>{if(state.phase==='turn'&&!confirm('离开会中止本次切磋，确认离开吗？'))return;session?.close(true);hint('已离开房间。');$('messages').replaceChildren();$('input').value=''};
addEventListener('pagehide',()=>{done=true;if(session?.joined)rpc({op:'disconnect'},true).catch(()=>{});session?.close(false)});
window.render_game_to_text=()=>JSON.stringify({mode,room,phase:state.phase,same:!!state.same,map:state.map,otherMap:state.otherMap,round:state.round,me:state.me?.hp,foe:state.foe?.hp,result:state.result,retrying:!!session?.retrying});
if(!secret){done=true;net('入口已失效');$('setup').hidden=true;$('status').textContent='请在游戏中按 F6 打开房间。';return}
render();poll();rpc({op:'status'}).catch(()=>{});
})();
