'use strict';
// Stock MK84S feature-report protocol; no firmware operations.
const MK84SWeb = (() => {
  const KEY='MK84S-Webhub:v2:state', LOCK='MK84S-Webhub:v2:write';
  const clone=x=>JSON.parse(JSON.stringify(x));
  const bytes=s=>Uint8Array.from(s.match(/[0-9a-f]{2}/gi)||[],v=>parseInt(v,16));
  const hex=b=>Array.from(b,v=>v.toString(16).padStart(2,'0')).join(' ');
  const same=(a,b)=>a.length===b.length&&a.every((v,i)=>v===b[i]);
  const obj=x=>x!==null&&typeof x==='object'&&!Array.isArray(x);
  const matches=d=>d.vendorId===0x05ac&&d.productId===0x024f&&d.collections.some(c=>c.usagePage===1&&c.usage===6&&c.featureReports.some(r=>r.reportId===0&&r.items.reduce((n,i)=>n+i.reportCount*i.reportSize,0)===512));
  function model(layout,native,template) {
    const slots=new Set(layout.map(k=>k.key_index));
    const normal=new Set(layout.map(k=>k.hid_code).filter(c=>c>=4&&c<=82));
    const nativeCodes=new Set(native.filter(a=>a.assignable).map(a=>a.code));
    const plain=new Set([...layout.map(k=>k.hid_code).filter(c=>c>=224&&c<=231),175,...nativeCodes]);
    const targets=new Set([...normal,...plain]), locked=new Set(native.filter(a=>!a.assignable).map(a=>a.slot));
    function mapping(m,layer,version=5) {
      if(!obj(m))throw Error('잘못된 키맵');
      const out={};
      for(const [key,v] of Object.entries(m)){
        const idx=Number(key),c=v&255,mods=v>>8;
        if(String(idx)!==key||!slots.has(idx)||!Number.isInteger(v)||v<0||v>4095||
           (version===1&&v>255)||!targets.has(c)||(plain.has(c)&&mods)||
           (version<5&&nativeCodes.has(c))||(layer===1&&locked.has(idx)))
          throw Error('미지원 키맵: Layer '+layer+', 슬롯 '+key);
        out[key]=v;
      }
      return out;
    }
    function profile(m={},l={}) {
      return {format:'mk84s-local-keymap',version:5,model:'MK84S',vid:'05AC',pid:'024F',secondary_block:'fn_layer',mapping:mapping(m,0),layer1:mapping(l,1)};
    }
    function decode(p) {
      if(!obj(p)||p.format!=='mk84s-local-keymap'||p.model!=='MK84S'||p.vid!=='05AC'||p.pid!=='024F'||![1,2,3,4,5].includes(p.version))throw Error('지원하지 않는 MK84S 프로필');
      if(p.version<4?(p.secondary_block!=='captured_defaults'||typeof p.experimental!=='boolean'||Object.hasOwn(p,'layer1')):(p.secondary_block!=='fn_layer'||!obj(p.layer1)))throw Error('잘못된 레이어 정보');
      return profile(mapping(p.mapping,0,p.version),mapping(p.version<4?{}:p.layer1,1,p.version));
    }
    function build(p) {
      const v=decode(p);
      const seq=template.map(x=>({api:x.api,wait_ms:x.wait_ms,data:bytes(x.hex).slice(1)}));
      if(seq.length!==34||seq.filter(x=>x.api==='SET').length!==26||seq.some(x=>x.data.length!==64||!['SET','GET'].includes(x.api)))throw Error('잘못된 통신 템플릿');
      for(const [start,ack,m] of [[4,14,v.mapping],[21,31,v.layer1]]){
        const raw=new Uint8Array(576);
        for(let j=0;j<9;j++)raw.set(seq[start+j].data,j*64);
        if(raw[574]!==170||raw[575]!==85)throw Error('잘못된 기본 블록');
        for(const [idx,value] of Object.entries(m))raw.set([2,value>>8,value&255,0],Number(idx)*4);
        for(let j=0;j<9;j++)seq[start+j].data=raw.slice(j*64,(j+1)*64);
        const sum=raw.reduce((a,b)=>a+b,0);
        seq[ack].data[4]=sum&255;seq[ack].data[5]=sum>>8;
      }
      return seq;
    }
    return {profile,decode,build,metadata:{api_version:'2.0.1',layout,blocked:[],verified:[...slots],targets:[...targets],experimental_sources:[],experimental_targets:[],modifier_targets:[...plain],native_actions:native,locked_layer1:[...locked]}};
  }
  async function transfer(d,seq,sleep=ms=>new Promise(r=>setTimeout(r,ms))){
    for(let i=0;i<seq.length;i++){
      const x=seq[i];
      try {
        if(!d.opened)throw Error('장치 연결 끊김');
        if(x.api==='SET')await d.sendFeatureReport(0,x.data);
        else {
          const r=await d.receiveFeatureReport(0),a=new Uint8Array(r.buffer,r.byteOffset,r.byteLength);
          if(!same(a,x.data)&&!(i===1&&a.length===64&&a.every(v=>v===0)))throw Error('ACK 불일치: '+hex(a));
        }
        if(x.wait_ms>=1)await sleep(Math.ceil(x.wait_ms));
      }catch(e){throw Error('전송 '+(i+1)+'/34 중단: '+e.message);}
    }
  }
  function create(m,env={nav:navigator,storage:localStorage}){
    const {nav,storage}=env;
    let device=null,transferring=false;
    const blank=()=>({draft:m.profile(),last:null,uncertain:false,auto:false,profiles:{},revision:0,fn_trial:null});
    function read(){
      const raw=storage.getItem(KEY);
      if(raw===null)return blank();
      const s=JSON.parse(raw);
      if(!obj(s)||typeof s.uncertain!=='boolean'||typeof s.auto!=='boolean'||!Number.isSafeInteger(s.revision)||s.revision<0||!obj(s.profiles)||Object.keys(s.profiles).length>32)throw Error('브라우저 저장 설정이 올바르지 않습니다. 원본을 보존했습니다.');
      s.draft=m.decode(s.draft);if(s.last!==null)s.last=m.decode(s.last);
      for(const n of Object.keys(s.profiles))s.profiles[n]=m.decode(s.profiles[n]);
      s.fn_trial=null;return s;
    }
    function commit(s){s.revision++;storage.setItem(KEY,JSON.stringify(s));return s;}
    const supported=()=>!!nav.hid&&!!nav.locks;
    const active=()=>!!device?.opened;
    function detached(d){if(d===device)device=null;}
    nav.hid?.addEventListener('disconnect',e=>detached(e.device));
    async function connect(){
      if(transferring)throw Error('전송 중에는 연결을 변경할 수 없습니다.');
      if(!supported())throw Error('WebHID 및 Web Locks를 지원하는 HTTPS Chromium 브라우저가 필요합니다.');
      if(active()){await device.close();device=null;return false;}
      // A user click is required. Reuse only an unambiguous existing grant.
      let list=(await nav.hid.getDevices()).filter(matches);
      if(list.length>1)throw Error('동일한 MK84S 설정용 장치가 여러 개입니다. 다른 장치를 분리하세요.');
      if(list.length===0){
        const chosen=await nav.hid.requestDevice({filters:[{vendorId:0x05ac,productId:0x024f}]});
        if(chosen.length===0)throw Error('장치 선택이 취소되었습니다. 키보드 연결 버튼을 다시 누르세요.');
        list=chosen.filter(matches);
        if(list.length===0)list=(await nav.hid.getDevices()).filter(matches);
      }
      if(list.length!==1)throw Error('64바이트 설정용 HID를 찾지 못했습니다. 유선 WIN 모드 및 USB DEVICE를 확인하세요.');
      const d=list[0];if(!d.opened)await d.open();
      if(!d.opened)throw Error('HID 장치를 열지 못했습니다.');
      device=d;return true;
    }
    function conflict(){const e=Error('다른 탭에서 설정이 변경되었습니다. 새로고침하세요.');e.conflict=true;return e;}
    async function api(path,b){
      if(path==='state')return {...m.metadata,state:read()};
      if(path==='probe')return {device:active()?'MK84S 연결됨':supported()?'장치 미연결':'WebHID 미지원 · Chrome/Edge/Whale HTTPS 필요'};
      if(!nav.locks)throw Error('Web Locks 미지원: 안전한 저장 및 전송 불가');
      return nav.locks.request(LOCK,async()=>{
        const s=read();
        if(!b||b.revision!==s.revision)throw conflict();
        if(path==='draft')s.draft=m.decode(b.profile);
        else if(path==='settings'){if(typeof b.auto!=='boolean')throw Error('잘못된 자동 적용 설정');s.auto=b.auto;}
        else if(path==='profile'){
          const n=b.name;if(typeof n!=='string'||n.length<1||n.length>60||n.trim()!==n||/[\x00-\x1f]/.test(n))throw Error('프로필 이름은 1~60자입니다.');
          const exists=Object.hasOwn(s.profiles,n);
          if(b.op==='save'){
            if(exists&&b.overwrite!==true)throw Error('이미 존재하는 이름입니다.');
            if(!exists&&Object.keys(s.profiles).length>=32)throw Error('최대 32개 프로필');
            Object.defineProperty(s.profiles,n,{value:m.decode(b.profile),enumerable:true,writable:true,configurable:true});
          }else if(b.op==='load'&&exists)s.draft=clone(s.profiles[n]);
          else if(b.op==='delete'&&exists)delete s.profiles[n];
          else throw Error('잘못된 프로필 작업');
        }else if(path==='recover'){
          if(b.restored!==true)throw Error('순정 기본값 복원 필요');
          s.uncertain=false;s.last=null;s.auto=false;
        }else if(path==='apply'){
          const p=m.decode(b.profile),d=device;
          if(s.uncertain||b.confirmed!==true||!active())throw Error('연결 및 전체 덮어쓰기 동의를 확인하세요.');
          if(b.automatic===true&&!s.auto)throw Error('자동 적용이 꺼져 있습니다.');
          if(b.automatic===true&&b.dedupe===true&&JSON.stringify(s.last)===JSON.stringify(p))return {state:s,message:'이미 마지막 전송과 동일합니다.',skipped:true};
          const seq=m.build(p);s.draft=p;s.uncertain=true;commit(s);transferring=true;
          try{
            await transfer(d,seq,env.sleep);
            if(device!==d||!d.opened)throw Error('전송 중 연결 상태 변경');
            s.last=p;s.uncertain=false;commit(s);
            return {state:s,message:'34개 WebHID 요청 완료. 실제 키 동작을 확인하세요.'};
          }catch(err){const e=Error(err.message+' · 재전송하지 마세요. 순정 기본값 복원 후 잠금을 해제하세요.');e.uncertain=true;throw e;}
          finally{transferring=false;}
        }else throw Error('지원하지 않는 작업');
        return {state:commit(s)};
      });
    }
    return {api,connect,active,key:KEY};
  }
  return {model,create,transfer,matches};
})();
