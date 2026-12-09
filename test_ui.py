"""Optional offline Chromium test. Requires playwright and Chromium; no device writes."""
import tempfile, threading, json, urllib.request, urllib.error
from pathlib import Path
from playwright.sync_api import sync_playwright
import bridge as b
with tempfile.TemporaryDirectory() as d:
    b.DATA=Path(d);b.STATE=b.DATA/'state.json';b.LOG=b.DATA/'log.txt'
    connected=[True];sent=[]
    b.probe=lambda:'MK84S 연결됨' if connected[0] else '대상 장치 확인 필요 (0개)'
    b.transfer=lambda seq:sent.append(seq)
    server=b.HTTPServer(('127.0.0.1',b.PORT),b.Handler)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    try:
        with sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox'])
            page=browser.new_page(viewport={'width':1200,'height':1000}); errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
            # Browser sandbox blocks local navigation; inject UI and relay fetch to real HTTP API.
            def relay(path,options):
                headers=options.get('headers',{});headers['Origin']=b.ORIGIN
                req=urllib.request.Request(b.ORIGIN+path,data=options.get('body','').encode() if options.get('method')=='POST' else None,headers=headers,method=options.get('method','GET'))
                try:response=urllib.request.urlopen(req,timeout=5)
                except urllib.error.HTTPError as e:response=e
                with response:return {'status':response.code,'body':json.load(response)}
            def open_ui(page, mode='normal'):
                def startup_relay(path,options):
                    r=relay(path,options)
                    if path=='/api/state' and mode=='old':
                        for key in ('api_version','experimental_sources','experimental_targets'):r['body'].pop(key,None)
                    if path=='/api/state' and mode=='missing':r['body'].pop('experimental_targets',None)
                    return r
                page.expose_function('relay',startup_relay)
                html=(b.BASE/'index.html').read_text().replace('__TOKEN__',b.TOKEN).replace('<script defer src="/app.js"></script>','').replace('<link rel="stylesheet" href="/style.css">','')
                page.set_content(html);page.add_style_tag(path=str(b.BASE/'style.css'))
                page.evaluate("()=>{window.fetch=async(path,options)=>{const r=await window.relay(path,options);return {ok:r.status<400,status:r.status,json:async()=>r.body}}}")
                page.add_script_tag(path=str(b.BASE/'app.js'))
            for mode,expected in [('old','버전이 다릅니다'),('missing','experimental_targets')]:
                bad=browser.new_page();bad_errors=[];bad.on('pageerror',lambda e:bad_errors.append(str(e)))
                open_ui(bad,mode);bad.wait_for_function("document.querySelector('#device').textContent==='시작 실패'")
                assert expected in bad.locator('#status').inner_text()
                assert bad.locator('#apply').is_disabled() and bad.locator('#auto').is_disabled()
                assert not sent and not bad_errors
                bad.close()
            page.on('dialog',lambda dialog:dialog.accept('게임') if dialog.type=='prompt' else dialog.accept())
            open_ui(page);page.wait_for_function("document.querySelector('#device').textContent==='MK84S 연결됨'")
            assert page.locator('.key').count()==84
            # exact text via role prevents F1 / F10 ambiguity.
            def keytarget(n):page.locator('#targets').get_by_role('button',name=n,exact=True).click()
            keytarget('F8');page.wait_for_timeout(700);assert not sent
            page.locator('#baseline').check();page.locator('#auto').click();page.wait_for_function("document.querySelector('#autoStatus').textContent==='자동 적용 활성'")
            keytarget('F9');keytarget('F10');page.wait_for_timeout(1000);assert len(sent)==1 and b.load_state()['last']['mapping']=={'55':67}
            page.locator('.key.selected').click(button='right');page.wait_for_timeout(900);assert len(sent)==2 and not b.load_state()['last']['mapping']
            keytarget('F8');page.wait_for_timeout(850);assert len(sent)==3
            page.locator('#profileSave').click();page.wait_for_function("document.querySelector('#profileList').value==='게임'")
            keytarget('F9');page.wait_for_timeout(850);assert len(sent)==4
            page.locator('#profileLoad').click();page.wait_for_function("document.querySelector('#mappingText').textContent.includes('F8')");assert len(sent)==4
            assert not page.locator('#baseline').is_checked()
            page.locator('#baseline').check();connected[0]=False;page.wait_for_function("document.querySelector('#device').textContent.includes('대상 장치')",timeout=6000)
            assert not page.locator('#baseline').is_checked()
            connected[0]=True;page.wait_for_function("document.querySelector('#device').textContent==='MK84S 연결됨'",timeout=6000)
            keytarget('F7');page.wait_for_timeout(850);assert len(sent)==4
            page.close();page=browser.new_page(viewport={'width':1200,'height':1000});page.on('pageerror',lambda e:errors.append(str(e)));open_ui(page);page.wait_for_function("document.querySelector('#mappingText').textContent.includes('F7')");assert page.locator('#auto').is_checked() and not page.locator('#baseline').is_checked();assert not errors,errors
            page.on('dialog',lambda dialog:dialog.accept())
            assert page.locator('.target').count()==84
            assert page.locator('#targets .target').filter(has_text='L Ctrl').is_enabled()
            assert page.locator('#targets .target').filter(has_text='Fn').is_enabled()
            keytarget('L Ctrl');page.wait_for_timeout(650)
            assert b.load_state()['draft']['mapping']=={'55':224} and len(sent)==4
            page.locator('#baseline').check();keytarget('R Alt');page.wait_for_timeout(950)
            assert len(sent)==5 and b.load_state()['last']['mapping']=={'55':230}
            page.locator('.key').filter(has_text='R Ctrl').click();keytarget('F9');page.wait_for_timeout(950)
            assert b.load_state()['draft']['mapping']['98']==66 and len(sent)==6
            page.locator('#layer1').click();page.locator('#keyboard .key').filter(has_text='Caps Lock').click();keytarget('F10');page.wait_for_timeout(1000)
            assert len(sent)==7 and b.load_state()['last']['layer1']=={'55':67} and b.load_state()['last']['mapping']=={'55':230,'98':66}
            page.locator('#layer0').click();page.locator('#keyboard .key').filter(has_text='Caps Lock').click();keytarget('Fn');page.wait_for_timeout(1000)
            assert len(sent)==8 and b.load_state()['last']['mapping']['55']==175 and b.load_state()['last']['layer1']=={'55':67}
            assert page.locator('.mod').first.is_disabled()
            page.locator('#layer1').click();page.locator('#resetLayer').click();page.wait_for_timeout(1000)
            assert len(sent)==9 and b.load_state()['last']['layer1']=={} and b.load_state()['last']['mapping']['55']==175
            keytarget('F10');page.wait_for_timeout(1000);assert len(sent)==10
            page.locator('#resetall').click();page.wait_for_timeout(1000)
            assert len(sent)==11 and not b.load_state()['last']['layer1'] and not b.load_state()['last']['mapping']
            assert not errors,errors
            assert page.locator('#keyboard .key.native').count()==25
            assert page.locator('#keyboard .key.fixed').count()==17
            assert page.locator('#keyboard .key.fixed:disabled').count()==17
            assert page.locator('#keyboard .key').filter(has_text='작업 보기').is_disabled()
            assert page.locator('#keyboard .key').filter(has_text='음소거').is_enabled()
            assert page.locator('#nativeTargets button').count()==8
            assert not page.locator('#testExport').count()
            page.locator('#nativeTargets').get_by_role('button',name='음소거',exact=True).click();page.wait_for_timeout(1000)
            assert len(sent)==12 and b.load_state()['last']['layer1']=={'55':181} and page.locator('#baseline').is_checked()
            assert page.locator('#auto').is_enabled()
            page.locator('#keyboard .key').filter(has_text='화면 -').click();keytarget('F8');page.wait_for_timeout(1000)
            assert len(sent)==13 and b.load_state()['last']['layer1']=={'55':181,'2':65}
            page.locator('#layer0').click();assert page.locator('#keyboard .key.fixed').count()==0
            page.locator('#keyboard .key').filter(has_text='F3').click();keytarget('F9');page.wait_for_timeout(1000)
            assert len(sent)==14 and b.load_state()['last']['mapping']=={'4':66}
            page.locator('#layer1').click();assert page.locator('#keyboard .key.selected').filter(has_text='Caps Lock').count()==1
            assert not errors,errors
            page.screenshot(path='/tmp/mk13-preview.png',full_page=True);browser.close()
    finally:server.shutdown();server.server_close()
print('PASS: browser UI, debounce, right click, profiles, disconnect/reconnect disarm, reload, no startup write')
