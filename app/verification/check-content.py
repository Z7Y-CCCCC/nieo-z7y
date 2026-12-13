"""Batch the catalogue's numbered tasks, common reward handlers and calendar in an isolated Lua process."""
from pathlib import Path
import csv, json, os, subprocess, sys, time
here=Path(__file__).resolve().parent
def main():
    start=time.monotonic()
    cmd=['/bin/bash','verification/check-archive.sh','--content']
    if os.name=='nt':cmd=['wsl.exe','-d','Ubuntu','-u','root','--exec',*cmd]
    p=subprocess.run(cmd,cwd=here.parent,stdin=subprocess.DEVNULL,capture_output=True,timeout=200)
    if p.returncode:raise RuntimeError((p.stdout+p.stderr).decode('utf8','replace')[-950:])
    out=json.loads(p.stdout.splitlines()[-1])
    assert out['calendarDays']==732 and out['configured']==5 and out['generic']==83
    assert out['starterChoices']==3 and len(out['tasks'])==88 and len(out['limited'])==10
    atlas=json.loads((here.parent/'gm/content.json').read_text(encoding='utf8'))
    names={int(r['key'][5:]):r['name'] for r in atlas['entries'] if r['key'].startswith('task-')}
    assert set(names)=={r['id'] for r in out['tasks']}
    audit=here/'audit'
    with (audit/'story-check.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f)
        w.writerow(('编号','名称','专用配置','接取 / 5 格进度 / 读档 / 完成 / 重复提交','返回奖励行','返回精灵号','实际赛尔豆变化','没有验证的部分'))
        for r in out.pop('tasks'):
            w.writerow((r['id'],names[r['id']],'有' if r['configured'] else '无','后端通过',r['rewardRows'],r['pet'],r['coinChange'],
                        '不证明原剧情、触发和领奖；无专用配置时只改任务状态'))
    out.update(numberedTasks=len(names),seconds=round(time.monotonic()-start,2),originalUI=False,
        scope='临时内存角色；前后端分开计数。10 个接口返回固定结果且未记分或发奖；不是逐个小游戏通关。')
    (audit/'story-summary.json').write_text(json.dumps(out,indent=2,ensure_ascii=False)+'\n',encoding='utf8')
    print('[ok]',len(names),'task IDs, 5 progress slots + reload, no duplicate rewards, 3 starters,',out['calendarDays'],
        'UTC+8 days,',len(out['limited']),'confirmed placeholder responses,',out['calls'],'handler calls')
if __name__=='__main__':main()
