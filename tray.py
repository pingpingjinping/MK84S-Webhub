"""Windows notification area, using only ctypes. No HID activity in this module."""
import ctypes as C
from ctypes import wintypes as W
import webbrowser

def run_tray(origin):
    u=C.WinDLL('user32',use_last_error=True);s=C.WinDLL('shell32',use_last_error=True);k=C.WinDLL('kernel32',use_last_error=True)
    LRESULT=C.c_ssize_t; WP=C.c_size_t; LP=C.c_ssize_t
    PROC=C.WINFUNCTYPE(LRESULT,W.HWND,W.UINT,WP,LP)
    def sig(dll,n,ret,*args):
        f=getattr(dll,n);f.restype=ret;f.argtypes=args;return f
    H=W.HANDLE; U=W.UINT; D=W.DWORD
    class WC(C.Structure):
        _fields_=[('style',U),('lpfnWndProc',PROC),('cbClsExtra',C.c_int),('cbWndExtra',C.c_int),('hInstance',H),('hIcon',H),('hCursor',H),('hbrBackground',H),('lpszMenuName',W.LPCWSTR),('lpszClassName',W.LPCWSTR)]
    class NID(C.Structure):
        _fields_=[('cbSize',D),('hWnd',W.HWND),('uID',U),('uFlags',U),('uCallbackMessage',U),('hIcon',H),('szTip',W.WCHAR*128),('dwState',D),('dwStateMask',D),('szInfo',W.WCHAR*256),('uTimeoutOrVersion',U),('szInfoTitle',W.WCHAR*64),('dwInfoFlags',D),('guidItem',C.c_byte*16),('hBalloonIcon',H)]
    notify=sig(s,'Shell_NotifyIconW',W.BOOL,D,C.POINTER(NID));default=sig(u,'DefWindowProcW',LRESULT,W.HWND,U,WP,LP)
    popup=sig(u,'CreatePopupMenu',H);append=sig(u,'AppendMenuW',W.BOOL,H,U,WP,W.LPCWSTR);track=sig(u,'TrackPopupMenu',W.BOOL,H,U,C.c_int,C.c_int,C.c_int,W.HWND,H);destroy_menu=sig(u,'DestroyMenu',W.BOOL,H)
    destroy=sig(u,'DestroyWindow',W.BOOL,W.HWND);foreground=sig(u,'SetForegroundWindow',W.BOOL,W.HWND);pos=sig(u,'GetCursorPos',W.BOOL,C.POINTER(W.POINT));post=sig(u,'PostMessageW',W.BOOL,W.HWND,U,WP,LP)
    quitmsg=sig(u,'PostQuitMessage',None,C.c_int);register_msg=sig(u,'RegisterWindowMessageW',U,W.LPCWSTR)
    msg_restart=register_msg('TaskbarCreated');callback=0x8001;nid=NID()
    @PROC
    def wnd(hwnd,msg,wp,lp):
        if msg==msg_restart and msg_restart:
            notify(0,C.byref(nid));return 0
        if msg==callback:
            if lp==0x203:webbrowser.open(origin)
            elif lp==0x205:
                menu=popup()
                if menu:
                    append(menu,0,1,'웹 설정 열기');append(menu,0x800,0,None);append(menu,0,2,'종료 (진행 중 전송 완료 후)')
                    pt=W.POINT();pos(C.byref(pt));foreground(hwnd)
                    cmd=track(menu,0x100|0x2,pt.x,pt.y,0,hwnd,None);destroy_menu(menu);post(hwnd,0,0,0)
                    if cmd==1:webbrowser.open(origin)
                    elif cmd==2:destroy(hwnd)
            return 0
        if msg==2:notify(2,C.byref(nid));quitmsg(0);return 0
        return default(hwnd,msg,wp,lp)
    instance=sig(k,'GetModuleHandleW',H,W.LPCWSTR)(None)
    icon=sig(u,'LoadIconW',H,H,C.c_void_p)(None,32512)
    wc=WC();wc.lpfnWndProc=wnd;wc.hInstance=instance;wc.lpszClassName='MK84SWebTray07';wc.hIcon=icon
    if not sig(u,'RegisterClassW',W.ATOM,C.POINTER(WC))(C.byref(wc)):raise C.WinError(C.get_last_error())
    hwnd=sig(u,'CreateWindowExW',W.HWND,D,W.LPCWSTR,W.LPCWSTR,D,C.c_int,C.c_int,C.c_int,C.c_int,W.HWND,H,H,C.c_void_p)(0,wc.lpszClassName,'MK84S Web',0,0,0,0,0,None,None,instance,None)
    if not hwnd:raise C.WinError(C.get_last_error())
    nid.cbSize=C.sizeof(NID);nid.hWnd=hwnd;nid.uID=1;nid.uFlags=7;nid.uCallbackMessage=callback;nid.hIcon=icon;nid.szTip='MK84S Web v1.3'
    if not notify(0,C.byref(nid)):destroy(hwnd);raise RuntimeError('시스템 트레이 아이콘을 만들 수 없습니다. START_CONSOLE.cmd를 사용하세요.')
    get=sig(u,'GetMessageW',C.c_int,C.POINTER(W.MSG),W.HWND,U,U);translate=sig(u,'TranslateMessage',W.BOOL,C.POINTER(W.MSG));dispatch=sig(u,'DispatchMessageW',LRESULT,C.POINTER(W.MSG))
    msg=W.MSG()
    try:
        while True:
            result=get(C.byref(msg),None,0,0)
            if result==0:break
            if result==-1:raise C.WinError(C.get_last_error())
            translate(C.byref(msg));dispatch(C.byref(msg))
    finally:notify(2,C.byref(nid))
