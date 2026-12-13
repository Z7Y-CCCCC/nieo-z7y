"""Console fallback; no CLI credentials or raw save fields."""
from pathlib import Path
import os, runpy, subprocess,sys
this=Path(__file__).resolve().with_name('launcher.py')
launcher=runpy.run_path(str(this))
def run():
    launcher['bundled']()
    print('尼尔号 · z7y 版本 1.1.0\n')
    print('1  开始游戏\n2  GM 工作台\n3  备份与恢复\n4  游玩指南\n5  检查安装包\n6  好友联机\n')
    choice=input('选择编号（回车取消）：').strip()
    if choice=='4':os.startfile(str(launcher['BASE']/'开始使用.html'));return
    if choice not in ('1','2','3','5','6'):return
    if choice=='5':launcher['execute']('verify');print('已核对程序和全部分卷。');return
    state=launcher['environment']('status')
    if state=='AVAILABLE':
        if launcher['MARKER'].exists():raise ValueError('已有存档标记，请先恢复原来的 Ubuntu 环境。')
        if input('将从本地分卷准备离线环境，需约 7 GB。继续请输入 Y：').strip().upper()!='Y':return
        launcher['execute']('install')
    if choice not in ('1','6') and not launcher['MARKER'].exists():
        raise ValueError('请先开始游戏，建角并正常退出。')
    script='native-check/no-reboot/start-local-game.py' if choice in ('1','6') else 'gm/server.py'
    extra=['--saves'] if choice=='3' else ['--friends'] if choice=='6' else []
    raise SystemExit(subprocess.call([sys.executable,'-I','-B','-X','utf8','-u',script,*extra],cwd=launcher['APP']))
if __name__=='__main__':
    try:run()
    except ValueError as e:print(e);sys.exit(1)
    except Exception:print('无法启动。请检查 WSL 2、Ubuntu 和分卷，然后查看「开始使用.html」。');sys.exit(1)
