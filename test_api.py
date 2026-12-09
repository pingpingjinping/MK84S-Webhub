import tempfile, threading, json, urllib.request, urllib.error
from pathlib import Path
import bridge as b, protocol as p, profiles
with tempfile.TemporaryDirectory() as d:
    b.DATA=Path(d);b.STATE=b.DATA/'state.json';b.LOG=b.DATA/'log.txt'
    b.persist({'draft':profiles.encode({}),'last':None,'uncertain':False})
    assert b.load_state()['auto'] is False and b.load_state()['profiles']=={}
    b.probe=lambda:'MK84S 연결됨'; sent=[]; b.transfer=lambda seq:sent.append(seq)
    server=b.HTTPServer(('127.0.0.1',b.PORT),b.Handler);threading.Thread(target=server.serve_forever,daemon=True).start()
    def post(path,body,token=b.TOKEN,origin=b.ORIGIN,revision=None):
        body={**body,"revision":b.load_state()["revision"] if revision is None else revision}
        req=urllib.request.Request(b.ORIGIN+'/api/'+path,json.dumps(body).encode(),{'Origin':origin,'Content-Type':'application/json','X-MK84S-Token':token})
        try:
            with urllib.request.urlopen(req) as r:return r.status,json.load(r)
        except urllib.error.HTTPError as e:return e.code,json.load(e)
    try:
        assert post('draft',{},'wrong')[0]==403
        assert post('draft',{},origin='https://example.org')[0]==403
        for path in ['/','/app.js','/style.css','/api/state','/api/probe']:
            with urllib.request.urlopen(urllib.request.Request(b.ORIGIN+path,headers={'X-MK84S-Token':b.TOKEN})) as r:assert r.status==200
        profile=profiles.encode({55:p.assignment(4,1)},{56:66})
        assert post('draft',{'profile':profile})[0]==200 and not sent
        assert b.load_state()['draft']==profile
        assert post('apply',{'profile':profile})[0]==400 and not sent
        assert post('apply',{'profile':profile,'confirmed':True})[0]==200 and len(sent)==1 and len(sent[0])==34
        assert b.load_state()['last']==profile
        exp=profiles.encode({2:65},{55:67})
        assert post('apply',{'profile':exp,'confirmed':True,'experimental_confirmed':True,'automatic':True})[0]==400
        assert post('settings',{'auto':True})[0]==200
        assert post('apply',{'profile':profile,'confirmed':True,'automatic':True,'dedupe':True})[1]['skipped'] and len(sent)==1
        assert post('apply',{'profile':exp,'confirmed':True,'experimental_confirmed':True,'automatic':True})[0]==200 and len(sent)==2
        assert post('profile',{'op':'save','name':'게임','profile':exp})[0]==200
        assert post('profile',{'op':'save','name':'게임','profile':profile})[0]==400
        assert post('draft',{'profile':profile})[0]==200
        assert post('profile',{'op':'load','name':'게임'})[1]['state']['draft']==exp and len(sent)==2
        assert post('profile',{'op':'delete','name':'게임'})[0]==200 and len(sent)==2
        assert post('draft',{'profile':profile},revision=0)[0]==409
        for idx,value in [(91,65),(98,66),(55,p.assignment(4,8)),(55,p.assignment(224)),(96,65),(55,175)]:
            rp=profiles.encode({idx:value},{56:66,55:67})
            assert rp['version']==5
            assert post('apply',{'profile':rp,'confirmed':True,'automatic':True})[0]==200
            seq=sent[-1];assert len(seq)==34
            for start,ack,expected in [(4,14,{idx:value}),(21,31,{56:66,55:67})]:
                raw=b''.join(bytes.fromhex(x['hex'])[1:] for x in seq[start:start+9]);assert len(raw)==576 and raw[-2:]==b'\xaa\x55'
                for slot,v in expected.items():
                    code,mods=p.unpack(v);assert raw[slot*4:slot*4+4]==bytes([2,mods,code,0])
                assert int.from_bytes(bytes.fromhex(seq[ack]['hex'])[5:7],'little')==sum(raw)
            assert profiles.decode(rp)==({idx:value},{56:66,55:67})
        old={'format':profiles.FORMAT,'model':'MK84S','vid':'05AC','pid':'024F','secondary_block':'captured_defaults','version':3,'experimental':True,'mapping':{'55':224}}
        assert profiles.decode(old)==({55:224},{})
        assert post('draft',{'profile':old})[1]['state']['draft']==profiles.encode({55:224})
        assert all(bytes.fromhex(a['hex'])==bytes.fromhex(b['hex']) for a,b in zip(p.build({}),p.TEMPLATE))
        # Migration of an in-progress v0.9 Fn trial must not auto-write.
        st=b.load_state();st['fn_trial']='secondary_a';st['auto']=True;st['draft']=old;b.persist(st)
        assert not b.load_state()['auto'] and b.load_state()['draft']['version']==5
        assert post('apply',{'profile':profile,'confirmed':True,'automatic':True})[0]==400
        assert post('apply',{'profile':profile,'confirmed':True})[0]==200 and b.load_state()['fn_trial'] is None
        assert len(p.NATIVE_CODES)==8 and len(p.LOCKED_LAYER1)==17
        assert post("settings",{"auto":True})[0]==200
        for code in sorted(p.NATIVE_CODES):
            native=profiles.encode({55:code},{56:code})
            n=len(sent)
            assert post('draft',{'profile':native})[0]==200 and len(sent)==n
            assert post('apply',{'profile':native,'confirmed':True,'automatic':True})[0]==200 and len(sent)==n+1
            for start,slot in [(4,55),(21,56)]:
                raw=b''.join(bytes.fromhex(x['hex'])[1:] for x in sent[-1][start:start+9]);assert raw[slot*4:slot*4+4]==bytes([2,0,code,0])
        n=len(sent)
        for slot in sorted(p.LOCKED_LAYER1):
            # Layer 0 remains editable at these same physical positions.
            profiles.encode({slot:65})
            bad={**profiles.encode({}),'layer1':{str(slot):65}}
            for endpoint in ('draft','apply'):
                assert post(endpoint,{'profile':bad,'confirmed':True})[0]==400
        for code in sorted(p.RETIRED_CODES):
            for field in ('mapping','layer1'):
                bad={**profiles.encode({}),field:{'55':code}}
                for endpoint in ('draft','apply'):
                    assert post(endpoint,{'profile':bad,'confirmed':True})[0]==400
                assert post('profile',{'op':'save','name':'blocked','profile':bad})[0]==400
        assert len(sent)==n
        # Existing v1.2 settings are backed up and pruned without a write.
        old_native={**profiles.encode({55:181},{56:185}),'mapping':{'55':181,'57':212},'layer1':{'56':185,'4':65}}
        st=b.load_state();st['draft']=old_native;st['last']=old_native;st['profiles']={'old':old_native};st['auto']=True;b.persist(st)
        original=b.STATE.read_bytes();st=b.load_state()
        assert st['draft']==profiles.encode({55:181},{56:185}) and st['profiles']['old']==st['draft'] and st['last'] is None and not st['auto']
        backups=list(b.DATA.glob('state-pre-v1.3-*.json'));assert len(backups)==1 and backups[0].read_bytes()==original
        assert 'migration_notice' in st and b.load_state()==st and len(sent)==n
        assert len(list(b.DATA.glob('state-pre-v1.3-*.json')))==1
        for start in (4,21):
            seq=p.build({55:181},{56:185});raw=b''.join(bytes.fromhex(x['hex'])[1:] for x in seq[start:start+9])
            if start==21:
                assert all(raw[i*4:i*4+4]==bytes(4) for i in p.LOCKED_LAYER1)
        for invalid in [{999:65},{55:175|(1<<8)},{55:224|(1<<8)},{55:0xB5|(1<<8)}]:
            try:p.build({},invalid);raise AssertionError('Invalid accepted')
            except ValueError:pass
        def fail(seq):raise RuntimeError('simulated failure')
        b.transfer=fail;assert post('apply',{'profile':profile,'confirmed':True})[0]==500;assert b.load_state()['uncertain'];assert post('apply',{'profile':profile,'confirmed':True})[0]==400
        assert post('recover',{'restored':True})[0]==200;assert not b.load_state()['uncertain']
        assert post('draft',{'profile':profiles.encode({})})[0]==200
    finally:server.shutdown();server.server_close()
print('PASS: HTTP resources, token/origin, draft persistence, confirmation, 34 mock requests, failure lock, recovery')
