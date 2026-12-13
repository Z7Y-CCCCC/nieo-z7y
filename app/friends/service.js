'use strict';
// This worker is only created by the self-hosted option. It does not receive
// the local game URL, RPC key, role ID, save or GM session.
let url, code, seat, paired=false, closed=false, started=false, seq=0, ack=0, active=false, waiting=0;
const queue=[], running=new Set(), post=(type,data)=>postMessage({type,data});
function endpoint(raw){
    let u;
    try{u=new URL(raw.trim())}catch{}
    if(!u||!(u.protocol==='https:'||(u.protocol==='http:'&&u.hostname==='127.0.0.1'&&u.port))||
       !['/','/z7y','/z7y/'].includes(u.pathname)||u.username||u.password||u.search||u.hash)
        throw Error('请填写可信房间服的 HTTPS 地址，路径为 /z7y。');
    return u.origin+'/z7y';
}
function request(body,signal,keepalive=false){
    return fetch(url,{method:'POST',headers:{'Content-Type':'application/json'},
        body:JSON.stringify(body),signal,mode:'cors',credentials:'omit',cache:'no-store',
        redirect:'error',referrerPolicy:'no-referrer',keepalive});
}
async function finish(msg){
    if(closed)return;
    closed=true;queue.length=0;
    for(const ctrl of running)ctrl.abort();
    if(msg)post('error',msg);
    if(seat){
        const ctrl=new AbortController(),timer=setTimeout(()=>ctrl.abort(),2500);
        try{await request({op:'leave',code,seat},ctrl.signal,true)}catch{}
        clearTimeout(timer);
    }
    post('done');close();
}
async function ask(body){
    // Delivery retries are safe: on send the server deduplicates by sequence;
    // on poll we acknowledge only after the local game has accepted the batch.
    const repeat=['poll','send'].includes(body.op);
    const until=Date.now()+(repeat?34500:14500);
    for(let i=0;!closed;i++){
        const ctrl=new AbortController();
        running.add(ctrl);
        const timer=setTimeout(()=>ctrl.abort(),Math.min(body.op==='poll'?19500:10000,Math.max(1000,until-Date.now())));
        let response,problem;
        try{
            const r=await request(body,ctrl.signal);
            if(!r.ok){
                if(r.status<500)problem=body.op==='create'?'创建失败，请检查房主口令或稍后重试。':'房间服拒绝了请求，请重新建房。';
            }else{
                const len=Number(r.headers.get('Content-Length'));
                if(len>131072)throw Error();
                const text=await r.text();
                if(text.length<=65536)response=JSON.parse(text);
            }
        }catch{}finally{clearTimeout(timer);running.delete(ctrl)}
        if(problem)throw Error(problem);
        if(response&&typeof response==='object'){
            if(response.closed)throw Error('房间已关闭或已过期，请让房主重新创建。');
            if(response.busy)throw Error('房间已有两个人，请向房主要新的房间码。');
            if(i>0)post('resumed');
            return response;
        }
        if(!repeat||i>=4||Date.now()>=until)break;
        if(i===0)post('retry');
        await new Promise(r=>setTimeout(r,350*(i+1)));
    }
    throw Error('无法连接房间服，请检查地址和网络，或改用「房间码」。');
}
async function send(){
    if(active||closed)return;
    active=true;
    try{
        while(!closed&&queue.length){
            const r=await ask({op:'send',code,seat,seq:++seq,data:queue[0]});
            if(r.ok!==true)throw Error('房间服未确认同步，请重新建房。');
            queue.shift();
        }
    }finally{active=false}
}
async function poll(){
    while(!closed&&!waiting){
        const r=await ask({op:'poll',code,seat,ack,paired});
        if(closed)return;
        if(!Array.isArray(r.events)||r.events.length>40||typeof r.paired!=='boolean'||(paired&&!r.paired))
            throw Error('房间服版本不匹配，请使用同一版程序。');
        if(r.paired&&!paired){paired=true;post('paired')}
        if(r.events.length){
            let n=ack;
            for(const event of r.events){
                if(!paired||!Array.isArray(event)||event.length!==2||event[0]!==++n||typeof event[1]!=='object')
                    throw Error('房间消息顺序不一致，请重新连接。');
            }
            waiting=n;post('events',r.events);return;
        }
    }
}
async function act(m){
    if(closed)return;
    if(m.op==='close')return finish();
    if(m.op==='start'&&!started){
        started=true;url=endpoint(m.url);
        let r;
        if(m.side===1){
            const n=new TextEncoder().encode(m.createKey).length;
            if(n<12||n>160)throw Error('请填写房主设置的创建口令（12–160 字节）。');
            r=await ask({op:'create',createKey:m.createKey});code=r.code;
        }else{
            code=m.input.trim().replace(/^z7ys[-\s]*/i,'').replace(/[\s-]/g,'').toLowerCase();
            if(!/^[0-9a-f]{24}$/.test(code))throw Error('请粘贴完整的 Z7YS 自建服房间码。');
            r=await ask({op:'join',code});
        }
        if(!/^[0-9a-f]{24}$/.test(code)||!/^[\w-]{43}$/.test(r.seat))throw Error('不是有效的 z7y 房间服。');
        seat=r.seat;
        if(m.side===1)post('code','Z7YS-'+code.toUpperCase().match(/.{4}/g).join('-'));
        return poll();
    }
    if(m.op==='ack'&&waiting&&m.n===waiting){ack=waiting;waiting=0;return poll()}
    if(m.op==='send'&&paired&&queue.length<160){queue.push(m.data);return send()}
    throw Error('房间同步繁忙，请重建房间。');
}
onmessage=e=>act(e.data).catch(err=>finish(err.message));
