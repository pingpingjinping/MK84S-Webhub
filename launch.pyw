import ctypes, traceback
from pathlib import Path
import bridge
try:
    bridge.main(tray=True)
except Exception as e:
    try:
        bridge.DATA.mkdir(parents=True,exist_ok=True)
        (bridge.DATA/'startup_error.txt').write_text(traceback.format_exc(),encoding='utf-8')
    except Exception:pass
    ctypes.windll.user32.MessageBoxW(None,str(e)+'\n\nClose any previous instance or use START_CONSOLE.cmd.','MK84S Web',0x10)
