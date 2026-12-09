"""Local-only browser bridge. Writes require an explicitly armed browser."""
import ctypes as C
import json, os, secrets, sys, tempfile, time, webbrowser, threading, shutil
from pathlib import Path
from http.server import BaseHTTPRequestHandler, HTTPServer
import profiles, protocol as p, hid_transport as hid
BASE=Path(__file__).resolve().parent
DATA=Path(os.environ.get('LOCALAPPDATA',str(BASE)))/'MK84S-Web'
STATE=DATA/'state.json'; LOG=DATA/'remap_log.txt'
API_VERSION='1.3'
PORT=8765; ORIGIN=f'http://127.0.0.1:{PORT}'; TOKEN=secrets.token_hex(32)
def blank(): return {'draft':profiles.encode({}),'last':None,'uncertain':False,'auto':False,'profiles':{},'revision':0,'fn_trial':None}
def load_state():
    if not STATE.exists(): return blank()
    s=json.loads(STATE.read_text(encoding='utf-8'))
    removed=0
    def clean(profile):
        nonlocal removed
        cleaned=profiles.encode(*profiles.decode(profile,migrate=True))
        n=sum(len(profile.get(k,{}))-len(cleaned[k]) for k in ('mapping','layer1'))
        removed+=n
        return cleaned,n
    s['draft'],_=clean(s['draft'])
    if s['last'] is not None:
        last,n=clean(s['last']);s['last']=None if n else last
    if type(s['uncertain']) is not bool: raise ValueError('Invalid state')
    s.setdefault('fn_trial',None);
    if s['fn_trial'] is not None and s['fn_trial'] not in p.FN_TRIALS:raise ValueError('Invalid Fn trial')
    s.setdefault('auto',False);
    if s['fn_trial'] is not None:s['auto']=False
    s.setdefault('profiles',{});s.setdefault('revision',0)
    if type(s['auto']) is not bool or type(s['revision']) is not int or s['revision']<0 or not isinstance(s['profiles'],dict) or len(s['profiles'])>32:raise ValueError('Invalid settings')
    for name,profile in s['profiles'].items():
        validate_name(name);s['profiles'][name],_=clean(profile)
    if removed:
        # Preserve exact pre-migration data; never overwrite a previous backup.
        fd,backup=tempfile.mkstemp(prefix='state-pre-v1.3-',suffix='.json',dir=DATA)
        os.close(fd);shutil.copyfile(STATE,backup)
        s['auto']=False;s['revision']+=1
        s['migration_notice']=f'이전 설정의 미지원 할당 {removed}개를 정리했습니다. 원본 백업: {Path(backup).name}. 장치에는 아직 반영하지 않았습니다.'
        persist(s)
    return s

def validate_name(name):
    if not isinstance(name,str) or not 1<=len(name)<=60 or name!=name.strip() or any(ord(c)<32 for c in name):raise ValueError('프로필 이름은 1~60자입니다.')
    return name

def commit(s):
    s['revision']+=1;persist(s)

def persist(s):
    DATA.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(dir=DATA)
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f:
            json.dump(s,f,indent=2);f.flush();os.fsync(f.fileno())
        os.replace(tmp,STATE)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)
def probe():
    if sys.platform!='win32': return 'Windows 전용 (현재 오프라인 테스트 환경)'
    k,h,s=hid.api();found=hid.candidates(k,h,s)
    return 'MK84S 연결됨' if len(found)==1 and '&mi_00#' in found[0].lower() else f'대상 장치 확인 필요 ({len(found)}개)'
def transfer(seq):
    if sys.platform!='win32': raise RuntimeError('Windows only')
    k,h,s=hid.api();found=hid.candidates(k,h,s)
    if len(found)!=1 or '&mi_00#' not in found[0].lower(): raise RuntimeError('Expected one matching MK84S collection')
    handle=hid.open_handle(k,found[0],0xc0000000)
    if handle in (hid.INVALID,None):handle=hid.open_handle(k,found[0],0)
    if handle in (hid.INVALID,None):raise C.WinError(C.get_last_error())
    try:
        if hid.inspect(h,handle)!=hid.TARGET:raise RuntimeError('Device mismatch')
        with LOG.open('a',encoding='utf-8') as log:
            log.write(f'\n{time.strftime("%Y-%m-%d %H:%M:%S")}\n')
            for i,x in enumerate(seq):
                expected=bytes.fromhex(x['hex']); buf=C.create_string_buffer(expected if x['api']=='SET' else bytes(65),65)
                C.set_last_error(0)
                fn=h.HidD_SetFeature if x['api']=='SET' else h.HidD_GetFeature
                ok=bool(fn(handle,buf,65));err=C.get_last_error();actual=bytes(buf.raw)
                log.write(f'{i+1:02}/34 {x["api"]} success={ok} err={err if not ok else 0} {actual.hex(" ")}\n');log.flush()
                if not ok:raise RuntimeError(f'Request {i+1} failed (error {err})')
                if x['api']=='GET' and actual!=expected and not (i==1 and actual==bytes(65)):
                    log.write('EXPECTED '+expected.hex(' ')+'\n');raise RuntimeError(f'Response {i+1} differs; stopped without retry')
                delay=x['wait_ms']/1000
                if delay>=.001:time.sleep(delay)
    finally:k.CloseHandle(handle)

class Handler(BaseHTTPRequestHandler):
    def log_message(self,fmt,*args):
        if sys.stderr is not None:super().log_message(fmt,*args)
    def reply(self,status,data,ctype='application/json; charset=utf-8'):
        if not isinstance(data,bytes):data=json.dumps(data,ensure_ascii=False).encode()
        self.send_response(status);self.send_header('Content-Type',ctype);self.send_header('Content-Length',str(len(data)))
        self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('Referrer-Policy','no-referrer');self.send_header('X-Frame-Options','DENY')
        self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'")
        self.end_headers();self.wfile.write(data)
    def host_ok(self):return self.headers.get('Host')==f'127.0.0.1:{PORT}'
    def do_GET(self):
        if not self.host_ok():return self.reply(403,{'error':'Forbidden host'})
        if self.path=='/':return self.reply(200,(BASE/'index.html').read_text(encoding='utf-8').replace('__TOKEN__',TOKEN).encode(),'text/html; charset=utf-8')
        if self.path in ('/app.js','/style.css'):
            return self.reply(200,(BASE/self.path[1:]).read_bytes(),'application/javascript; charset=utf-8' if self.path.endswith('.js') else 'text/css; charset=utf-8')
        if self.headers.get('X-MK84S-Token')!=TOKEN:return self.reply(403,{'error':'Forbidden'})
        try:
            if self.path=='/api/state':return self.reply(200,{'api_version':API_VERSION,'state':load_state(),'layout':p.LAYOUT,'blocked':sorted(p.BLOCKED),'verified':sorted(p.VERIFIED),'targets':sorted(p.TARGETS),'experimental_sources':sorted(p.EXPERIMENTAL_SOURCES),'experimental_targets':sorted(p.EXPERIMENTAL_TARGETS),'modifier_targets':sorted(p.PLAIN_ONLY),'native_actions':p.NATIVE_ACTIONS,'locked_layer1':sorted(p.LOCKED_LAYER1)})
            if self.path=='/api/probe':return self.reply(200,{'device':probe()})
            return self.reply(404,{'error':'Not found'})
        except Exception as e:return self.reply(500,{'error':str(e)})
    def do_POST(self):
        if not self.host_ok() or self.headers.get('Origin')!=ORIGIN or self.headers.get('X-MK84S-Token')!=TOKEN or self.headers.get('Content-Type')!='application/json':return self.reply(403,{'error':'Forbidden'})
        try:
            n=int(self.headers.get('Content-Length','0'))
            if not 0<n<=65536:raise ValueError('Invalid body size')
            data=json.loads(self.rfile.read(n));s=load_state()
            if not isinstance(data,dict) or type(data.get('revision')) is not int or data['revision']!=s['revision']:
                return self.reply(409,{'error':'다른 창에서 설정이 변경되었습니다. 새로고침하세요.','conflict':True})
            if self.path=='/api/settings':
                if type(data.get('auto')) is not bool:raise ValueError('Invalid auto preference')
                if s['fn_trial'] is not None and data['auto']:raise ValueError('Fn 실험 중 자동 적용 불가')
                s['auto']=data['auto'];commit(s);return self.reply(200,{'state':s})
            if self.path=='/api/profile':
                name=validate_name(data.get('name'));op=data.get('op')
                if op=='save':
                    if name in s['profiles'] and data.get('overwrite') is not True:raise ValueError('이미 존재하는 이름입니다.')
                    if name not in s['profiles'] and len(s['profiles'])>=32:raise ValueError('최대 32개 프로필을 저장할 수 있습니다.')
                    m,l=profiles.decode(data['profile']);s['profiles'][name]=profiles.encode(m,l)
                elif op=='load':s['draft']=s['profiles'][name]
                elif op=='delete':del s['profiles'][name]
                else:raise ValueError('Invalid profile operation')
                commit(s);return self.reply(200,{'state':s})
            if self.path=='/api/recover':
                if data.get('restored') is not True:raise ValueError('Manual stock restore required')
                s['uncertain']=False;s['last']=None;s['fn_trial']=None;s['auto']=False;commit(s);return self.reply(200,{'state':s})
            if self.path not in ('/api/draft','/api/apply'):return self.reply(404,{'error':'Not found'})
            mapping,layer1=profiles.decode(data['profile']);profile=profiles.encode(mapping,layer1)
            if self.path=='/api/draft':
                s['draft']=profile;commit(s);return self.reply(200,{'state':s})
            if s['uncertain']:raise ValueError('Previous transfer uncertain. Restore stock defaults and unlock first.')
            if data.get('confirmed') is not True:raise ValueError('Full overwrite confirmation required')
            if s['fn_trial'] is not None and data.get('automatic') is True:raise ValueError('Fn 실험 중 자동 적용 불가')
            if probe()!='MK84S 연결됨':raise ValueError('MK84S 연결을 확인하세요.')
            if data.get('automatic') is True:
                if not s['auto']:raise ValueError('자동 적용이 꺼져 있습니다.')
                if data.get('dedupe') is True and s['last']==profile:return self.reply(200,{'state':s,'message':'이미 마지막 전송과 동일합니다.','skipped':True})
            seq=p.build(mapping,layer1);s['draft']=profile;s['uncertain']=True;commit(s)
            try:transfer(seq)
            except Exception as e:return self.reply(500,{'error':str(e),'uncertain':True})
            s['last']=profile;s['uncertain']=False;s['fn_trial']=None;commit(s)
            return self.reply(200,{'state':s,'message':'34개 HID 요청 완료. 실제 키 동작을 확인하세요.'})
        except Exception as e:return self.reply(400,{'error':str(e)})

def main(tray=False):
    try:server=HTTPServer(('127.0.0.1',PORT),Handler)
    except OSError as e:raise RuntimeError('포트 8765를 열 수 없습니다. 기존 MK84S 트레이 프로그램을 종료한 뒤 다시 시작하세요. ('+str(e)+')') from e
    try:load_state() # migrate only after obtaining exclusive listening port
    except Exception:
        server.server_close();raise
    print(f'MK84S Web v1.3: {ORIGIN}\nLocal state: {STATE}\nStop with Ctrl+C after any write finishes.',flush=True)
    threading.Timer(.4,lambda:webbrowser.open(ORIGIN)).start()
    if tray:
        from tray import run_tray
        worker=threading.Thread(target=server.serve_forever,daemon=False);worker.start()
        try:run_tray(ORIGIN)
        finally:server.shutdown();worker.join();server.server_close()
        return
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:server.server_close()
if __name__=='__main__':main('--tray' in sys.argv)
