"""Offline, human-readable cross-check of the curated catalogue, byte tests and preview index."""
from collections import Counter
from html import escape as h
from pathlib import Path
import csv, json, sys, hashlib, base64

SCRIPT = """
const el = id => document.getElementById(id);
const items = Array.from(document.querySelectorAll('article'));
const fields = ['q','group','state','photos'];
const simplify = s => s.toLowerCase().replace(/\s+/g,'');
// Keep fields separate: "部分实测" + "首领与对战" must not match "实测首领".
const index = items.map(r => Array.from(r.querySelectorAll('em,h2,p,small,li,figcaption'),
  n => simplify(n.textContent)).concat(simplify(r.dataset.group)).join('|'));
function filter() {
  const text = simplify(el('q').value), group = el('group').value, state = el('state').value;
  let n=0;
  items.forEach((r,i) => {
    const yes=(!group||r.dataset.group===group)&&(!state||r.dataset.state===state)&&
      (!el('photos').checked||r.dataset.pic==='yes')&&(!text||index[i].includes(text));
    r.hidden=!yes;
    if(yes)n++;
  });
  el('count').textContent=n+' / '+items.length+' 项';
  el('empty').hidden=n!==0;
}
function reset() {
  el('q').value=el('group').value=el('state').value='';
  el('photos').checked=false;
}
for(const id of fields) el(id).addEventListener('input',filter);
for(const b of document.querySelectorAll('[data-filter]'))b.onclick=()=>{
  reset();const k=b.dataset.filter;
  if(k==='pvp')el('q').value='好友房间';
  else if(k==='bosses')el('q').value='实测首领';
  else if(k==='played')el('state').value='原版实测';
  else if(k)el('group').value=k;
  filter();
};
function jump(){
  if(location.hash==='#minis'){reset();el('group').value='小游戏';}
  if(location.hash==='#events'){reset();el('group').value='主题活动';}
  if(location.hash==='#bosses'){reset();el('q').value='实测首领';}
  filter();
}
addEventListener('hashchange',jump);jump();
"""

def render(root):
    gm=root/'app/gm'
    audit=root/'app/verification/audit'
    load=lambda f:json.loads(f.read_text(encoding='utf8'))
    def read(n):
        with (audit/n).open(encoding='utf-8-sig',newline='') as f:return list(csv.reader(f))[1:]
    data=load(gm/'content.json')
    art=load(gm/'previews/manifest.json')
    previews={r[1]:r for r in read('preview-availability.csv') if r[0] in data['groups']}
    checked=read('z7y-content-check.csv')
    matrix=load(audit/'battle-matrix.json')
    world=load(audit/'world-summary.json')
    assets=load(audit/'z7y-asset-check.json')
    ui=load(audit/'catalog-ui.json')
    stats=load(audit/'preview-report.json')
    rows=data['entries']
    assert len(rows)==len(checked)==len(previews)==ui['cards']==assets['catalogue']
    assert Counter(r['state'] for r in rows)==data['states']
    assert Counter(r['group'] for r in rows)==data['groups']
    assert not assets['fileIssues'] and not assets['httpFailures'] and not matrix['errors'] and not matrix['failures']
    assert all(r['fail']==0 and r['pass']>0 for r in matrix['stats'].values())
    assert len([r for r in checked if r[2]=='通过'])==assets['contentPassed']
    assert len([r for r in checked if r[0]=='小游戏' and r[2]=='通过'])==assets['miniPassed']
    assert sum(r[2]=='双端处理器通过' for r in read('world-routes.csv'))==world['pairedRoutes']
    assert all(load(audit/('native-'+n+'.json'))['returnedToMap'] for n in ('server','short','manual'))
    assert {r['key'] for r in rows if '实测首领' in r['note']}=={'spt-34','spt-42','spt-47','spt-70','spt-216'}
    for mid,num in ((17,42),(22,34)):
        field=load(audit/('field-'+str(mid)+'.json'))
        assert (field['map'],field['species'],field['settlements'])==(mid,num,1)
        assert all(field[k] for k in ('victory','persisted','mapListAfterVictory','originalClient'))
    story=load(audit/'story-summary.json')
    tasks={int(r[0]):r for r in read('story-check.csv')}
    assert len(tasks)==story['numberedTasks']==88 and story['generic']==83
    grids={(g['kind'],str(n)):(g,i) for g in art['grids'] for i,n in enumerate(g['ids'])}
    groups,states=data['groups'],data['states']
    def options(d):
        return ''.join('<option value="'+h(k)+'">'+h(k)+' · '+str(v)+'</option>' for k,v in d.items())
    def picture(r,kind):
        k=r['key']
        if kind=='无图':return ''
        if k in art['scenes']:
            name,caption=art['scenes'][k][0]
            big,small='frame-'+name+'.webp','thumb-'+name+'.webp'
            assert big in art['files'] and small in art['files'],k
            return '<figure><a href="app/gm/previews/'+h(big)+'" title="查看原图"><img loading="lazy" src="app/gm/previews/'+h(small)+'" alt="'+h(caption)+'"></a><figcaption>'+h(kind)+'</figcaption></figure>'
        what,id=('pet',r.get('pet')) if kind=='精灵形象' else ('item',r.get('relatedItem'))
        g,i=grids[(what,str(id))]
        assert g['file'] in art['files']
        style='background-image:url(app/gm/previews/%s);background-size:%dpx %dpx;background-position:-%dpx -%dpx'%(g['file'],64*g['cols'],64*g['rows'],64*(i%g['cols']),64*(i//g['cols']))
        return '<figure><span role="img" aria-label="'+h(kind)+'" style="'+h(style)+'"></span><figcaption>'+h(kind)+' · 非实景</figcaption></figure>'
    cards=[]
    rank={n:i for i,n in enumerate(('原版实测','部分实测','后端验证','仅打开界面','仅见海报','仅见资源','未打通','需在线对端'))}
    for row,f in zip(rows,checked,strict=True):
        k=row['key'];g=row['group'];s=row['state'];v=previews[k]
        assert [g,row['name']]==f[:2] and s==f[4] and row['note']==f[5] and not f[6],k
        assert v[0]==g and v[2]==row['name'] and v[5]==s and int(f[3])==len(set(row['files'])),k
        assert f[2]==('通过' if row['files'] else '无路径')
        shot=picture(row,v[3])
        tag='verified' if s=='原版实测' else 'partial' if s in ('后端验证','部分实测') else 'gap' if s in ('未打通','需在线对端') else ''
        proof=('<details><summary>资源已核对 · '+f[3]+' 个文件</summary><ul>'+''.join('<li>'+h(n)+'</li>' for n in row['files'])+'</ul></details>') if row['files'] else '<small>记录或海报 · 无独立资源路径</small>'
        if k.startswith('task-'):
            task=tasks[int(k[5:])]
            assert task[1]==row['name'] and task[3]=='后端通过'
            proof='<small>后端已测：接取、五格进度、读档、完成、重复提交。'+('只保存状态，无专用剧情或奖励。' if task[2]=='无' else '有本地专用配置，不等于原版通关。')+'</small>'+proof
        block='<article data-group="'+h(g)+'" data-state="'+h(s)+'" data-pic="'+('yes' if shot else 'no')+'"><div><div class="tags"><em class="'+tag+'">'+h(s)+'</em>'+h(g)+'</div><h2>'+h(row['name'])+'</h2><p>'+h(row['note'])+'</p>'+proof+'</div>'+shot+'</article>'
        cards.append((rank[s],block))
    assert sum('data-pic="yes"' in v for _,v in cards)==stats['entries']
    digest=base64.b64encode(hashlib.sha256(SCRIPT.encode()).digest()).decode()
    html='''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src 'self' file:; style-src 'unsafe-inline'; script-src 'sha256-'''+digest+'''\'; object-src 'none'; base-uri 'none'">
<title>功能检查 · z7y 1.1.0</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f2f5fa;color:#142541;font:15px/1.65 "Microsoft YaHei UI",sans-serif}
main{width:min(1100px,100%);padding:24px;margin:auto}header{background:#142541;color:#fff;border-radius:18px;padding:26px 30px}
h1,h2,p,figure{margin:0}h1{font-size:30px;margin:7px 0}header p{color:#dce8f9;max-width:820px}header a{color:#77f4de;text-underline-offset:4px}
nav,.filters,.tools,.tags{display:flex;align-items:center;flex-wrap:wrap;gap:10px}nav{justify-content:space-between}nav b{color:#77f4de}
.links{margin:14px 0 3px;display:flex;gap:8px 20px;flex-wrap:wrap;font-size:14px}a{color:#1850a6}
.filters{margin-top:20px}button,select,input{font:inherit;color:inherit;border:1px solid #b6c8df;border-radius:9px;background:#fff;padding:8px 12px;min-width:0;max-width:100%}input[type=search]{flex:1 1 260px}input[type=checkbox]{accent-color:#15685d}button,summary,select,label{cursor:pointer}button:hover,button:focus-visible{border-color:#1d5cbe;background:#e6efff}*:focus-visible{outline:3px solid #3083df;outline-offset:2px}
.tools{margin:10px 0 14px}.tools button{font-size:14px;padding:5px 12px}output{margin-left:auto;font-weight:bold;color:#245496;font-variant-numeric:tabular-nums}
article{display:flex;align-items:center;justify-content:space-between;gap:18px;background:#fff;border:1px solid #dce5f2;border-radius:14px;padding:19px 22px;margin-bottom:10px}article>div{min-width:0}article[hidden]{display:none}
article p,li{overflow-wrap:anywhere}article p{color:#405572}h2{font-size:19px;margin:7px 0 4px}.tags,small,summary,figcaption{font-size:13px;color:#526782}details,small{margin-top:9px;display:block}summary{display:list-item;color:#23559b}li{font:13px/1.6 Consolas,monospace}ul{padding-left:20px}
em{font:inherit;font-weight:600;font-style:normal;background:#eef1f6;border-radius:6px;padding:2px 9px;color:#4b5c75}.verified{background:#ddf7ec;color:#106347}.partial{background:#e6efff;color:#1c51a7}.gap{background:#fff0e8;color:#963a17}
figure{width:164px;flex-shrink:0;text-align:center}figure img{display:block;width:100%;border-radius:8px}figure span{display:block;width:64px;height:64px;margin:auto;border-radius:8px}figcaption{margin:4px 0 0}footer{margin:22px 0}
@media(max-width:660px){main{padding:12px}header{padding:19px}h1{font-size:24px}article{align-items:flex-start;padding:16px;flex-direction:column;gap:10px}figure{width:175px;max-width:100%}select{flex:1 1 130px}.filters>label{width:100%}.tools{gap:7px}.tools button{padding:5px 9px}}
</style></head><body><main id="top"><header><nav><b>z7y　/　1.1.0</b><a href="开始使用.html">返回游玩指南</a></nav>
<h1>哪些能玩，哪些只留下了文件？</h1>'''
    html+=f'''<p>共 {len(rows)} 条。原版窗口实际操作过 {states['原版实测']} 条，另有 {states['部分实测']} 条只验证了部分步骤。图像、资源和服务端检查都不等于完整通关。</p>
<p>原包读取 {assets['scanned']:,} 个资源，逐字节核对 {assets['localHTTP']:,} 条本地路径。{world['pairedRoutes']} 张公共地图通过双端消息测试，不代表全部能从星图进入。</p></header>
<div class="links"><a href="app/verification/audit/z7y-minigames.csv">小游戏清单</a><a href="app/verification/audit/story-check.csv">剧情检查</a><a href="app/verification/audit/world-routes.csv">地图检查</a><a href="app/verification/audit/command-coverage.csv">服务端命令</a><a href="app/verification/audit/z7y-content-check.csv">全部检查记录</a></div>
<div class="filters"><input type="search" id="q" aria-label="搜索名称、说明或文件" placeholder="输入雷伊、潜水装、任务编号等"><select id="group" aria-label="分类"><option value="">所有分类</option>{options(groups)}</select><select id="state" aria-label="实测状态"><option value="">所有状态</option>{options(states)}</select><label><input id="photos" type="checkbox"> 只看有图</label></div>
<div class="tools"><button data-filter="played">原版实测</button><button data-filter="bosses">实测首领</button><button data-filter="主题活动">主题活动</button><button data-filter="小游戏">小游戏</button><button data-filter="pvp">好友联机</button><button data-filter="">全部重置</button><output id="count" aria-live="polite"></output></div>
<noscript>已列出全部条目。未开启脚本时请用浏览器的查找功能。</noscript><p id="empty" hidden>没有符合条件的条目。可以清除筛选或换个关键词。</p>'''
    html+=''.join(v for _,v in sorted(cards,key=lambda v:v[0]))
    html+='<footer><a href="#top">回到顶部</a>　·　<a href="开始使用.html#friends">如何和朋友玩</a></footer></main><script>'+SCRIPT+'</script></body></html>'
    (root/'功能检查.html').write_text(html,encoding='utf8',newline='\n')
    print('[ok] catalogue, proof and previews cross-checked:',len(cards),stats['entries'],'with pictures')

if __name__=='__main__':render(Path(sys.argv[1]).resolve())
