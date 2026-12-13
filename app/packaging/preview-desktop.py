"""Render only our own off-screen Tk launcher, never another desktop/window."""
from pathlib import Path
import sys, ctypes as c, tkinter as tk, subprocess, runpy, time
from ctypes import wintypes as w
base=Path(sys.argv[1]).resolve()
code=runpy.run_path(str(base/'app/packaging/desktop.py'))
user=c.WinDLL('user32',use_last_error=True);gdi=c.WinDLL('gdi32',use_last_error=True)
user.SetProcessDPIAware()
def fn(lib,name,result,*args):
    f=getattr(lib,name);f.argtypes=args;f.restype=result;return f
ptr=c.c_void_p;integer=c.c_int;uint=c.c_uint32
class Bitmap(c.Structure):
    _fields_=[('size',uint),('width',integer),('height',integer),('planes',c.c_uint16),('depth',c.c_uint16),
            ('compress',uint),('bytes',uint),('x',integer),('y',integer),('used',uint),('important',uint)]
root=tk.Tk();hub=code['Hub'](root,True)
try:
    root.wm_attributes('-alpha',0.01)
    root.geometry('862x568+22+22')
    root.lower()
    hub.handle('status','READY SAVED')
    root.update_idletasks();root.update()
    for _ in range(6):
        time.sleep(.08);root.update()
    width,height=root.winfo_width(),root.winfo_height();assert (width,height)==(862,568)
    hwnd=fn(user,'GetAncestor',ptr,ptr,uint)(root.winfo_id(),2)
    pid=uint()
    fn(user,'GetWindowThreadProcessId',uint,ptr,ptr)(hwnd,c.byref(pid))
    assert pid.value==__import__('os').getpid()
    dc=fn(user,'GetDC',ptr,ptr)(hwnd)
    tmp=fn(gdi,'CreateCompatibleDC',ptr,ptr)(dc)
    bmp=fn(gdi,'CreateCompatibleBitmap',ptr,ptr,integer,integer)(dc,width,height)
    select=fn(gdi,'SelectObject',ptr,ptr,ptr);old=select(tmp,bmp)
    assert fn(user,'PrintWindow',integer,ptr,ptr,uint)(hwnd,tmp,3)
    select(tmp,old)
    h=Bitmap(c.sizeof(Bitmap),width,-height,1,32,0,width*height*4,0,0,0,0)
    buf=c.create_string_buffer(width*height*4)
    assert fn(gdi,'GetDIBits',integer,ptr,ptr,uint,uint,ptr,ptr,uint)(tmp,bmp,0,height,buf,c.byref(h),0)==height
    print('render colors',len(set(buf.raw[::479])))
    assert len(set(buf.raw[::479]))>35
    fn(gdi,'DeleteObject',integer,ptr)(bmp);fn(gdi,'DeleteDC',integer,ptr)(tmp)
    fn(user,'ReleaseDC',integer,ptr,ptr)(hwnd,dc)
    dest=Path(__file__).resolve().parents[1]/'verification/audit/z7y-launcher.png'
    subprocess.run(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','bgr0','-s',f'{width}x{height}','-i','pipe:0',
                   '-frames:v','1','-threads','1',str(dest)],input=buf.raw,check=True)
    # Exercise real bindings with fake side effects. Never open a player's saved game.
    calls=[];hub.run=lambda op:calls.append(op)
    hub.play.event_generate('<ButtonPress-1>',x=18,y=18);hub.play.event_generate('<ButtonRelease-1>',x=18,y=18)
    hub.verify.invoke()
    assert calls==['play','verify']
    hub.friend.invoke()
    assert calls==['play','verify','play'] and hub.room_request.is_set()
    hub.room_request.clear()
    hub.handle('play','GAME_OPEN')
    hub.friend.invoke()
    hub.play.invoke();assert calls==['play','verify','play'] and hub.gm.on and hub.room_request.is_set()
    hub.handle('play','END');hub.handle('status','AVAILABLE NEW')
    assert not hub.saves.on and not hub.gm.on and hub.play.on
    print('[ok] real Tk render + keyboard/mouse action routing on disposable UI')
finally:root.destroy()
