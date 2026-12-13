"""z7y desktop. Only the requested operation is delegated to a child process."""
import os, sys, tkinter as tk
from tkinter import messagebox
import subprocess, queue, threading, runpy
from pathlib import Path
from functools import partial

HERE=Path(__file__).resolve().parent
BASE=HERE.parents[1]
TEAL='#66e8d3';INK='#142541';PALE='#f2f5fb';SOFT='#536482';BLUE='#215ec7'
ERRORS={
    'host':'请检查 WSL 2、Ubuntu 和 Linux 组件后重试。详细要求见游玩指南。',
    'wsl':'未能进入 Ubuntu。请检查 WSL 2 和 Ubuntu，或使用已安装的 Python 3.11–3.13，再重新检查。',
    'orphan':'检测到存档入口，但原环境缺失。请先恢复原来的 Ubuntu，未新建或覆盖存档。',
    'first':'请先进入游戏建角，正常退出后再打开 GM 工作台。',
    'missing':'缺少分卷。请完整解压，确保 data 目录与 z7y.cmd 在一起。',
    'space':'Ubuntu 可用空间不足。请预留至少 7 GB 后重试。',
    'conflict':'发现不匹配的旧环境，已停止，以免影响进度。请查看游玩指南。',
    'damaged':'分卷不完整或校验失败。请从私有备份恢复完整版本，现有环境未覆盖。',
    'install':'未完成环境准备。请核对磁盘空间、Ubuntu 组件和安装包。',
    'play':'游戏没有正常启动，或已提前退出。请检查已有窗口和安装包后重试。',
    'gm':'GM 没能打开。请确认已经建角、已设置默认浏览器，再重试。',
    'files':'程序文件不完整。请解压整个 z7y 文件夹，不要单独移动启动入口。'}
ERRORS['saves']=ERRORS['gm']
FONT='Microsoft YaHei UI'
def font(size,bold=False):return (FONT,-size,'bold' if bold else 'normal')
def rect(c,x,y,x2,y2,r,fill,**opts):
    pts=(x+r,y,x2-r,y,x2,y,x2,y+r,x2,y2-r,x2,y2,x2-r,y2,x+r,y2,x,y2,x,y2-r,x,y+r,x,y)
    return c.create_polygon(*pts,smooth=True,splinesteps=24,fill=fill,**opts)

class Tile(tk.Canvas):
    """Keyboard and pointer input share a single enabled state."""
    def __init__(self,parent,x,y,w,h,name,callback,kind,subtitle=None):
        super().__init__(parent,width=w,height=h,bg=INK if kind=='play' else PALE,takefocus=1,
                         highlightthickness=0,bd=0)
        self.w,self.h,self.kind,self.name,self.fn,self.sub=w,h,kind,name,callback,subtitle
        self.place(x=x,y=y,width=w,height=h)
        self.on=True;self.hot=False;self.press=False
        self.bind('<Enter>',lambda e:self.hover(True));self.bind('<Leave>',lambda e:self.hover(False))
        self.bind('<FocusIn>',lambda e:self.paint());self.bind('<FocusOut>',lambda e:self.paint())
        self.bind('<Button-1>',self.down);self.bind('<ButtonRelease-1>',self.up)
        self.bind('<Return>',self.invoke);self.bind('<space>',self.invoke)
        self.paint()
    def hover(self,v):
        self.hot=v
        if not v:self.press=False
        self.paint()
    def invoke(self,event=None):
        if self.on:self.fn()
        return 'break'
    def down(self,e):
        if self.on:self.focus_set();self.press=True;self.paint()
    def up(self,e):
        ok=self.press and 0<=e.x<self.w and 0<=e.y<self.h
        self.press=False;self.paint()
        if ok:self.invoke()
    def state(self,on,name=None):
        if name is not None:self.name=name
        self.on=on;self.configure(cursor='hand2' if on else '',takefocus=int(on));self.paint()
    def paint(self):
        self.delete('all')
        w=self.w;h=self.h;play=self.kind=='play'
        active=self.on and (self.hot or self.focus_get() is self)
        color=(('#49d9c3' if self.press else '#86f5e0' if active else TEAL) if self.on else '#82aab7') if play else ('#e9f0ff' if self.press else '#ffffff' if self.on else '#f6f8fc')
        outline=('#b4fff3' if play else '#3874d8') if active else (color if play else '#d8e1f0')
        rect(self,1,1,w-2,h-2,14 if self.kind!='verify' else 11,color,outline=outline,width=2 if active else 1)
        fg=INK if self.on else '#6a7b92'
        if play:
            self.create_polygon(57,20,57,38,72,29,fill=INK)
            self.create_text(89,29,anchor='w',fill=INK,font=font(19,True),text=self.name)
        elif self.kind=='verify':
            self.create_text(w/2,h/2,fill='#264b82' if self.on else SOFT,font=font(13),text=self.name)
        else:
            art=BLUE if self.on else '#7b90ac'
            def path(*pts):self.create_line(*pts,fill=art,width=2,capstyle='round',joinstyle='round')
            if self.kind=='gm':
                for y,cx in [(25,31),(37,39)]:
                    path(21,y,cx-3,y);path(cx+3,y,46,y)
                    self.create_oval(cx-3,y-3,cx+3,y+3,outline=art,width=2)
            elif self.kind=='saves':
                path(23,20,39,20,46,27,46,43,23,43,23,20)
                path(28,20,28,27,38,27,38,20);path(28,43,28,35,40,35,40,43)
            else:
                path(34,24,28,21,21,21,21,41,28,41,34,44,40,41,47,41,47,21,40,21,34,24,34,44)
            self.create_text(21,67,anchor='w',font=font(18,True),fill=fg,text=self.name)
            self.create_text(21,93,anchor='w',font=font(13),fill=SOFT,text=self.sub)
class Hub:
    def __init__(self,win,preview=False):
        self.win=win;self.preview=preview
        self.installed=self.available=self.saved=self.game=self.warn=False
        self.queue=queue.Queue();self.busy=None;self.gm_wait=False;self.done=False
        self.test_result=0
        win.title('尼尔号  ·  z7y 版本');win.configure(bg=PALE)
        win.resizable(False,False);win.protocol('WM_DELETE_WINDOW',self.close)
        w,h=862,568
        if preview:win.geometry(f'{w}x{h}+{win.winfo_screenwidth()+120}+60')
        else:win.geometry(f'{w}x{h}+{max(0,(win.winfo_screenwidth()-w)//2)}+{max(10,(win.winfo_screenheight()-h)//2-22)}')
        try:win.iconbitmap(str(HERE/'z7y.ico'))
        except tk.TclError:pass
        c=tk.Canvas(win,bg=PALE,bd=0,highlightthickness=0,width=w,height=h)
        c.place(x=0,y=0,width=w,height=h)
        c.create_rectangle(0,0,w,304,fill=INK,width=0)
        outer=tk.Canvas(win,bg='#100d38',highlightthickness=0,bd=0)
        outer.place(x=400,y=0,width=462,height=304)
        self.galaxy=tk.PhotoImage(file=str(HERE/'galaxy.png'))
        outer.create_image(-484,-181,anchor='nw',image=self.galaxy)
        outer.create_polygon(0,0,53,0,13,304,0,304,fill=INK)
        outer.create_line(58,0,18,304,fill='#5976bc')
        def text(x,y,s,size,color,bold=False):
            c.create_text(x,y,anchor='w',text=s,font=font(size,bold),fill=color)
        c.create_polygon(54,30,68,38,68,54,54,62,40,54,40,38,fill=TEAL)
        c.create_polygon(43,50,55,36,64,50,55,45,50,52,fill=INK)
        c.create_polygon(46,52,62,52,54,57,fill='white')
        text(80,46,'z7y 版本',18,'#82f0df',True)
        text(170,47,'1.0.0',13,'#b8c9e8')
        text(38,111,'赛尔号 1 · 尼尔号',36,'#ffffff',True)
        text(40,157,'本地单人版　·　服务端随游戏自动启停',15,'#d7e1f4')
        text(32,338,'管理与帮助',14,'#50627d',True)
        self.play=Tile(win,38,198,224,59,'开始游戏',self.start,'play')
        self.gm=Tile(win,30,358,259,119,'GM 工作台',partial(self.run,'gm'),'gm','精灵、装扮、地图和战斗设置')
        self.saves=Tile(win,302,358,259,119,'备份与恢复',partial(self.run,'saves'),'saves','查看本机备份，找回之前的进度')
        self.guide=Tile(win,574,358,259,119,'游玩指南',self.help,'guide','图文路线、功能总结与常见问题')
        self.verify=Tile(win,698,505,134,40,'检查安装包',self.check,'verify')
        self.bg=c;self.dot=c.create_oval(34,521,43,530,width=0,fill=BLUE)
        self.status=c.create_text(54,525,anchor='w',font=font(14),width=626,fill=SOFT,text='正在检查本机环境…')
        self.sync()
        self.win.after(140,self.drain)
    def info(self,s,color=BLUE):
        self.bg.itemconfigure(self.dot,fill=color);self.bg.itemconfigure(self.status,text=s,fill='#963822' if color=='#be4d32' else SOFT)
    def error(self,s):self.info(s,'#be4d32')
    def good(self,s):self.info(s,'#108574')
    def sync(self):
        self.play.state(not self.busy and not self.game and (self.installed or self.available),
            '游戏运行中' if self.game else '正在检查' if self.busy in ('status','verify') else '请稍候' if self.busy else '准备并启动' if self.available and not self.installed else '开始游戏')
        for t in (self.gm,self.saves):t.state(not self.gm_wait and not self.busy and self.saved and self.installed)
        self.verify.state(not self.busy and not self.game,'检查安装包' if self.installed or self.available else '重新检查')
    def close(self):
        if self.game or self.busy in ('play','install'):
            self.info('请等当前操作完成。游戏已打开时，请先关闭游戏窗口并等待备份。');return
        self.done=True;self.win.destroy()
    def help(self):
        try:os.startfile(str(BASE/'开始使用.html'))
        except OSError:self.error('请用浏览器打开同目录下的「开始使用.html」。')
    def start(self):
        if self.installed:self.run('play');return
        if self.available and messagebox.askokcancel('首次准备','将从本地分卷在 Ubuntu 中准备专用环境，约需 7 GB 可用空间。完成后自动启动游戏，不覆盖已有环境。',parent=self.win):
            self.run('install')
    def check(self):self.run('verify' if self.installed or self.available else 'status')
    def run(self,op):
        if self.busy or (self.game and op not in ('gm','saves')):return
        if op in ('gm','saves'):
            if self.gm_wait:return
            self.gm_wait=True
        else:self.busy=op
        self.sync()
        self.info({'play':'正在启动本地服务与游戏，首次加载可能需要一些时间…','verify':'正在核对程序与全部分卷…','status':'正在检查本机环境…','install':'正在准备原客户端和离线环境，请保留窗口…'}.get(op,'正在打开工作台…'))
        def task():
            result=1;opened=False
            try:
                with subprocess.Popen([sys.executable,'-I','-B','-X','utf8','-u',str(HERE/'launcher.py'),op],cwd=BASE,
                      creationflags=subprocess.CREATE_NO_WINDOW,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL) as p:
                    for line in p.stdout:
                        s=line.decode('utf8','replace').strip()
                        self.queue.put((op,s))
                        if s.startswith('ERROR '):opened=True
                    result=p.wait()
            except OSError:pass
            self.queue.put((op,'END' if not result else 'FAILED' if opened else 'BROKEN'))
        threading.Thread(target=task,daemon=True).start()
    def drain(self):
        while not self.queue.empty():
            op,s=self.queue.get_nowait();self.handle(op,s)
        if not self.done:self.win.after(140,self.drain)
    def handle(self,op,s):
        if s.startswith('ERROR '):self.error(ERRORS.get(s[6:],ERRORS['files']))
        elif s.startswith('PART '):
            _,kind,n,total=s.split()
            self.info(('正在检查' if op=='verify' else '正在准备')+('运行环境' if kind=='engine' else '原客户端')+'　'+n+' / '+total+'　请保留窗口')
        elif s.startswith(('AVAILABLE ','READY ')):
            self.installed=s.startswith('READY ');self.available=not self.installed
            self.saved=s.endswith(' SAVED')
            if self.installed:self.good('本机环境就绪　·　已找到存档入口，游戏运行时 GM 只读。' if self.saved else '本机环境就绪　·　请先进入游戏建角并正常退出，再打开 GM。')
            else:self.info('首次使用需准备离线环境，约需 7 GB 可用空间。')
        elif s=='GAME_OPEN':
            self.busy=None;self.game=True;self.good('本地服务端已启动，正在打开游戏。关闭游戏后会自动备份。')
        elif s=='GM_OPEN':
            self.gm_wait=False;self.good('已请求打开默认浏览器。关闭 GM 时，请点页面中的「退出后台」。')
        elif s=='SAVING':self.info('游戏正在退出，等待本机加密备份…')
        elif s=='SAVED':self.good('游戏已关闭，已核对本机加密备份。')
        elif s=='BACKUP_WARNING':self.error('本次自动备份未完成。请在「备份与恢复」中核对。')
        elif s=='RUNNING':self.good('启动器已在运行。请切换到已有游戏窗口。')
        elif s in ('VERIFIED','VERIFIED_NEW'):self.good('校验通过　·　程序、原客户端和运行环境分卷完整。')
        elif s in ('END','FAILED','BROKEN'):
            if s=='BROKEN':self.error(ERRORS['files'])
            if op in ('gm','saves'):self.gm_wait=False
            else:self.busy=None
            if op=='play':
                self.game=False;self.saved=(Path(os.environ['LOCALAPPDATA'])/'NieoArchive/player.lab').is_file()
            if op=='install' and s=='END' and self.installed:self.run('play')
            if op=='status' and self.preview:self.test_result=0 if self.installed or self.available else 1
        self.sync()

def main():
    import ctypes
    try:ctypes.windll.user32.SetProcessDPIAware()
    except Exception:pass
    preview=sys.argv[1:]==['--check-start']
    win=tk.Tk()
    if preview:win.withdraw()
    hub=Hub(win,preview)
    def finish():
        if hub.busy:win.after(130,tick);return
        assert hub.play.on and hub.verify.on and hub.guide.on
        assert hub.gm.on==hub.saves.on==hub.saved
        hub.handle('play','GAME_OPEN');assert not hub.play.on and not hub.verify.on
        hub.handle('play','END');assert hub.play.on
        hub.handle('status','AVAILABLE NEW');assert not hub.gm.on and not hub.saves.on
        print('[ok] z7y starter: real local status, controls, active lock and fresh-install state',flush=True)
        win.destroy()
    hub.run('status')
    if preview:
        def tick():
            try:finish()
            except Exception:hub.test_result=1;win.destroy()
        win.after(250,tick)
        win.after(100000,lambda:sys.exit(2))
    win.mainloop()
    return hub.test_result
if __name__=='__main__':sys.exit(main())
