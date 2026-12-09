import ctypes as C
from ctypes import wintypes as W
import sys, time, json, pathlib, traceback

BASE = pathlib.Path(__file__).resolve().parent
VID, PID = 0x05AC, 0x024F
class GUID(C.Structure):
    _fields_=[('Data1',W.DWORD),('Data2',W.WORD),('Data3',W.WORD),('Data4',C.c_ubyte*8)]
class IFACE(C.Structure):
    _fields_=[('cbSize',W.DWORD),('InterfaceClassGuid',GUID),('Flags',W.DWORD),('Reserved',C.c_size_t)]
class ATTR(C.Structure):
    _fields_=[('Size',W.ULONG),('VendorID',W.USHORT),('ProductID',W.USHORT),('VersionNumber',W.USHORT)]
class CAPS(C.Structure):
    _fields_=[(n,W.USHORT) for n in ['Usage','UsagePage','InputReportByteLength','OutputReportByteLength','FeatureReportByteLength']]+[('Reserved',W.USHORT*17)]+[(n,W.USHORT) for n in ['NumberLinkCollectionNodes','NumberInputButtonCaps','NumberInputValueCaps','NumberInputDataIndices','NumberOutputButtonCaps','NumberOutputValueCaps','NumberOutputDataIndices','NumberFeatureButtonCaps','NumberFeatureValueCaps','NumberFeatureDataIndices']]

def api():
    k=C.WinDLL('kernel32',use_last_error=True); h=C.WinDLL('hid',use_last_error=True); s=C.WinDLL('setupapi',use_last_error=True)
    def f(d,n,rest,args):
        a=getattr(d,n); a.restype=rest; a.argtypes=args; return a
    P=C.c_void_p; D=W.DWORD; B=W.BOOL; H=W.HANDLE
    f(k,'CreateFileW',H,[W.LPCWSTR,D,D,P,D,D,H]); f(k,'CloseHandle',B,[H])
    f(h,'HidD_GetHidGuid',None,[C.POINTER(GUID)]); f(h,'HidD_GetAttributes',C.c_ubyte,[H,C.POINTER(ATTR)])
    f(h,'HidD_GetPreparsedData',C.c_ubyte,[H,C.POINTER(P)]); f(h,'HidD_FreePreparsedData',C.c_ubyte,[P]); f(h,'HidP_GetCaps',C.c_long,[P,C.POINTER(CAPS)])
    f(h,'HidD_SetFeature',C.c_ubyte,[H,P,W.ULONG]); f(h,'HidD_GetFeature',C.c_ubyte,[H,P,W.ULONG]);
    f(s,'SetupDiGetClassDevsW',H,[C.POINTER(GUID),W.LPCWSTR,H,D]); f(s,'SetupDiEnumDeviceInterfaces',B,[H,P,C.POINTER(GUID),D,C.POINTER(IFACE)])
    f(s,'SetupDiGetDeviceInterfaceDetailW',B,[H,C.POINTER(IFACE),P,D,C.POINTER(D),P]); f(s,'SetupDiDestroyDeviceInfoList',B,[H])
    return k,h,s
INVALID=C.c_void_p(-1).value

def enumerate_paths(s,h):
    guid=GUID(); h.HidD_GetHidGuid(C.byref(guid)); ds=s.SetupDiGetClassDevsW(C.byref(guid),None,None,0x12)
    if ds in (INVALID,None): raise C.WinError(C.get_last_error())
    try:
        i=0
        while True:
            info=IFACE(); info.cbSize=C.sizeof(info)
            if not s.SetupDiEnumDeviceInterfaces(ds,None,C.byref(guid),i,C.byref(info)):
                err=C.get_last_error()
                if err==259: break
                raise C.WinError(err)
            i+=1; size=W.DWORD()
            s.SetupDiGetDeviceInterfaceDetailW(ds,C.byref(info),None,0,C.byref(size),None)
            if size.value<8: continue
            b=C.create_string_buffer(size.value); C.cast(b,C.POINTER(W.DWORD))[0]=8 if C.sizeof(C.c_void_p)==8 else 6
            if s.SetupDiGetDeviceInterfaceDetailW(ds,C.byref(info),b,size,None,None):
                yield C.wstring_at(C.addressof(b)+4)
    finally: s.SetupDiDestroyDeviceInfoList(ds)

def open_handle(k,path,access):
    return k.CreateFileW(path,access,3,None,3,0,None)
def inspect(h,handle):
    a=ATTR(); a.Size=C.sizeof(a)
    if not h.HidD_GetAttributes(handle,C.byref(a)): return None
    p=C.c_void_p(); c=CAPS()
    if not h.HidD_GetPreparsedData(handle,C.byref(p)): return None
    try:
        if h.HidP_GetCaps(p,C.byref(c))!=0x00110000: return None
        return (a.VendorID,a.ProductID,c.UsagePage,c.Usage,c.FeatureReportByteLength)
    finally: h.HidD_FreePreparsedData(p)
TARGET=(VID,PID,1,6,65)
def candidates(k,h,s):
    found=[]
    for path in enumerate_paths(s,h):
        if 'vid_05ac&pid_024f' not in path.lower(): continue
        handle=open_handle(k,path,0)
        if handle in (INVALID,None):
            print('Cannot inspect:',path, C.get_last_error()); continue
        try:
            caps=inspect(h,handle); print('HID:',path,'caps:',caps)
            if caps==TARGET: found.append(path)
        finally: k.CloseHandle(handle)
    return found

def load_sequences():
    data=json.loads((BASE/'sequences.json').read_text(encoding='utf-8'))
    for seq in data.values():
        if len(seq)!=34 or sum(x['api']=='SET' for x in seq)!=26 or sum(x['api']=='GET' for x in seq)!=8:
            raise ValueError('Invalid captured sequence')
        for x in seq:
            b=bytes.fromhex(x['hex'])
            if len(b)!=65 or b[0]!=0 or not (0<=x['wait_ms']<=100):
                raise ValueError('Invalid report')
    return data

def main():
    if sys.platform!='win32': raise RuntimeError('Windows only')
    sequences=load_sequences()
    k,h,s=api(); found=candidates(k,h,s)
    if len(found)!=1: raise RuntimeError(f'Expected exactly one matching HID collection; found {len(found)}. Disconnect other identical VID/PID devices.')
    path=found[0]
    if '&mi_00#' not in path.lower(): raise RuntimeError('Unexpected USB interface. No reports sent.')
    print('\\nMATCH FOUND. No reports sent.')
    print('WARNING: Replays entire captured remap and a second settings block.')
    print('Use ONLY if all other mappings and macros are defaults. Keep a second keyboard available.')
    print('Close stock settings app and capture tool. Connect MK84S by USB in WIN mode.')
    print('1: Caps Lock -> F8   3: Restore captured default blocks   Enter: quit')
    choice=input('Choice: ').strip()
    if choice not in sequences: return
    if input('Type DEFAULTS to confirm overwriting both blocks: ').strip().upper()!='DEFAULTS':
        print('Cancelled: nothing sent.'); return
    with open(BASE/'write_log_v02.txt','a',encoding='utf-8') as log:
        def record(msg):
            print(msg,flush=True); log.write(msg+'\\n'); log.flush()
        record(f'\\n{time.strftime("%Y-%m-%d %H:%M:%S")} choice={choice} version=0.2')
        handle=open_handle(k,path,0xC0000000)
        if handle in (INVALID,None):
            record(f'Read/write open unavailable: {C.get_last_error()}; trying metadata-only HID handle.')
            handle=open_handle(k,path,0)
        if handle in (INVALID,None): raise C.WinError(C.get_last_error())
        try:
            if inspect(h,handle)!=TARGET: raise RuntimeError('Device changed; nothing sent')
            sequence=sequences[choice]
            for i,x in enumerate(sequence,1):
                expected=bytes.fromhex(x['hex'])
                buf=C.create_string_buffer(expected if x['api']=='SET' else bytes(65),65)
                C.set_last_error(0)
                start=time.perf_counter()
                fn=h.HidD_SetFeature if x['api']=='SET' else h.HidD_GetFeature
                ok=bool(fn(handle,buf,65))
                err=C.get_last_error()
                end=time.perf_counter()
                actual=bytes(buf.raw)
                record(f"{i:02}/34 {x['api']} success={ok} error={err if not ok else 0} duration_ms={(end-start)*1000:.2f} {actual.hex(' ')}")
                if not ok:
                    raise RuntimeError('HID request failed; no retry. Restore via stock app if needed.')
                if x['api']=='GET':
                    if actual!=expected:
                        record('EXPECTED '+expected.hex(' '))
                        record('MISMATCH offsets: '+str([j for j in range(65) if actual[j]!=expected[j]]))
                        raise RuntimeError('Unexpected device response; stopped without further reports. Restore via stock app if needed.')
                    record('RESPONSE MATCH')
                # Match the captured delay after USB request completion, not the interval between starts.
                # Skip sub-millisecond sleep: Python/Windows scheduling is not precise at this scale.
                delay=x['wait_ms']/1000
                if delay>=.001: time.sleep(delay)
            record('All 34 calls succeeded; all 8 responses matched. Test actual key behavior.')
            record('To restore, run again and choose 3, or use the stock settings app.')
        except Exception as e:
            record('STOP: '+str(e))
            raise
        finally: k.CloseHandle(handle)

if __name__=='__main__':
    try: main()
    except Exception as e: print('ERROR:',e); sys.exit(1)
