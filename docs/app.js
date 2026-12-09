'use strict';
const $=id=>document.getElementById(id); let backend;
let state,layout,blocked,verified,targets,experimental_sources,experimental_targets,modifier_targets,native_actions,locked_layer1,selected=55,layer=0,busy=true,saveTimer=null,ready=false,connected=false,checking=false,armed=false,lastInArm=false,stale=false,profileChoice="";
const API_VERSION='2.0.2';
const startupControls=[...document.querySelectorAll('button,input,select')];
startupControls.forEach(e=>e.disabled=true);
const modbits=[...document.querySelectorAll('.mod')];
const special={esc:'Esc',backspace:'Backspace','page up':'PgUp','page down':'PgDn',print:'PrtSc',space:'Space',enter:'Enter',del:'Del',insert:'Ins',fn:'Fn',Caps:'Caps Lock',tab:'Tab'};
const modifiers={224:'L Ctrl',225:'L Shift',226:'L Alt',227:'L Win',228:'R Ctrl',229:'R Shift',230:'R Alt',231:'R Win'};
const punctuation={45:'-',46:'=',47:'[',48:']',49:'\\',51:';',52:"'",53:'`',54:',',55:'.',56:'/',74:'Home',77:'End'};
const name=k=>modifiers[k.hid_code]||punctuation[k.hid_code]||special[k.name]||k.name;
const byIndex=i=>layout.find(k=>k.key_index===i), byCode=c=>layout.find(k=>k.hid_code===c);
const draft=()=>state.draft, map=()=>layer===0?draft().mapping:draft().layer1, enabled=i=>!blocked.includes(i)&&(layer!==1||!locked_layer1.includes(i));
const clone=o=>JSON.parse(JSON.stringify(o));
function status(msg,error=false){$('status').textContent=msg;$('status').classList.toggle('error',error)}
async function api(path,body){return backend.api(path,body)}
async function connectDevice(){
 if(busy||checking||stale)return;
 checking=true;busy=true;disarm();render();
 status('WebHID 연결 처리 중…');
 try{
   await backend.connect();
   connected=backend.active();
   if(!connected){status('연결 해제 · 장치 설정 유지');return;}
   // Commit any pending draft without sending it. Only subsequent edits auto-apply.
   await flush();
   if(state.uncertain){status('연결 완료 · 이전 전송 상태 불명. 순정 기본값 복원 후 잠금을 해제하세요.',true);return;}
   if(!state.auto)await mutate('settings',{auto:true});
   connected=backend.active();
   if(connected&&!stale&&!state.uncertain){
     $('baseline').checked=true;
     armed=true;lastInArm=false;
     status('WebHID 연결 완료 · 자동 적용 ON · 다음 키 변경부터 전송합니다.');
   }else{disarm();status('연결 상태가 변경되었습니다. 다시 연결하세요.',true);}
 }catch(e){
   connected=backend.active();disarm();
   if(e.conflict)stale=true;
   if(e.uncertain)state.uncertain=true;
   status(e.message,true);
 }
 finally{
   checking=false;busy=false;
   await probe();render();
 }
}
const nativeAt=i=>native_actions.find(a=>a.slot===i), nativeCode=c=>native_actions.find(a=>a.code===c);
function label(v){return [...[[1,'Ctrl'],[2,'Shift'],[4,'Alt'],[8,'Win']].filter(([b])=>(v>>8)&b).map(([,n])=>n),(nativeCode(v&255)?.label||name(byCode(v&255)))].join('+')}
function syncMods(){const v=map()[selected];modbits.forEach(b=>b.checked=!!((v||0)>>8&Number(b.value)))}
function pos(b,k){b.style.left=((k.x-73)/651*100)+'%';b.style.top=((k.y-31)/249*100)+'%';b.style.width=(k.w/651*100)+'%';b.style.height=(k.h/249*100)+'%'}
function render(){if(!state)return;if(!enabled(selected)){selected=55;syncMods()}const m=map();const keyboard=$('keyboard');keyboard.replaceChildren();
 for(const k of layout){const i=k.key_index,n=layer===1?nativeAt(i):null,b=document.createElement('button');b.type='button';b.className='key'+(i===selected?' selected':'')+(i in m?' assigned':'')+(experimental_sources.includes(i)?' experimental':'')+(n&&!(i in m)?' native':'')+(!enabled(i)?' fixed':'');pos(b,k);b.disabled=busy||stale||!enabled(i);b.title=name(k)+(blocked.includes(i)?' · 미지원':!enabled(i)?' · 순정 기능 고정 (편집 불가)':'')+(i in m?' → '+label(m[i]):'')+(n?' · 순정 Fn: '+n.label:'');b.setAttribute('aria-label',b.title);if(i in m){const a=document.createElement('small');a.textContent=name(k);b.append(a);const c=document.createElement('strong');c.textContent=label(m[i]);b.append(c)}else if(n){const a=document.createElement('small');a.textContent=name(k);b.append(a);const c=document.createElement('strong');c.textContent=n.short+(!enabled(i)?' 🔒':'');b.append(c)}else b.textContent=name(k);b.onclick=()=>{selected=i;syncMods();render()};b.oncontextmenu=e=>{e.preventDefault();if(!busy&&!stale&&enabled(i)&&i in m){delete m[i];selected=i;syncMods();changed()}};keyboard.append(b)}
 $('selected').textContent=name(byIndex(selected));$('mappingText').textContent=selected in m?'현재 초안: '+label(m[selected]):(layer===0?'현재 초안: 기본 기능':'현재 초안: '+(nativeAt(selected)?.label||'순정 Fn 기본값 (매뉴얼 미표기)'));$('count').textContent='L0 '+Object.keys(draft().mapping).length+'개 · L1 '+Object.keys(draft().layer1).length+'개 변경';for(const n of [0,1]){$('layer'+n).setAttribute('aria-pressed',String(layer===n));$('layer'+n).disabled=busy||stale;}
 const area=$('targets');area.replaceChildren();for(const k of layout){const c=k.hid_code,exp=modifier_targets.includes(c),b=document.createElement('button');b.type='button';b.className='target'+((m[selected]&255)===c?' active':'');pos(b,k);b.textContent=name(k);b.title=name(k)+(!targets.includes(c)?' · 미지원':'');b.disabled=busy||stale||!enabled(selected)||!targets.includes(c);b.onclick=()=>{const mods=exp?0:modbits.reduce((a,x)=>a+(x.checked?Number(x.value):0),0);m[selected]=c|(mods<<8);syncMods();changed()};area.append(b)}

 const nativeArea=$('nativeTargets');nativeArea.replaceChildren();
 for(const a of native_actions.filter(x=>x.assignable)){const b=document.createElement('button');b.type='button';b.className='nativeTarget'+((m[selected]&255)===a.code?' active':'');b.textContent=a.label;b.title=a.label;b.disabled=busy||stale||!enabled(selected);b.onclick=()=>{m[selected]=a.code;syncMods();changed()};nativeArea.append(b)}
 $('migrationNotice').hidden=!state.migration_notice;$('migrationNotice').textContent=state.migration_notice||'';
 $('last').textContent=state.last?'마지막 전송: '+'L0 '+Object.keys(state.last.mapping).length+'개 · L1 '+Object.keys(state.last.layer1).length+'개 변경 (로컬 기록)':'마지막 전송 기록 없음';$('recoverBox').hidden=!state.uncertain;
 const names=Object.keys(state.profiles).sort((a,b)=>a.localeCompare(b));const list=$('profileList');list.replaceChildren(new Option('저장된 프로필 선택',''));for(const n of names)list.add(new Option(n,n));list.value=names.includes(profileChoice)?profileChoice:'';
 $('auto').checked=state.auto;$('autoStatus').textContent=armed?'자동 적용 활성':state.auto?'대기 · 전체 덮어쓰기 동의 필요':'수동 적용';$('autoStatus').classList.toggle('armed',armed);
 for(const id of ['resetall','resetLayer','import','file','export','baseline','recover','auto','profileList','profileSave'])$(id).disabled=busy||stale;
 $('probe').disabled=busy||checking||stale;$('baseline').disabled=busy||stale||!connected||state.uncertain;
 $('baselineHint').textContent=stale?'다른 탭에서 변경됨 · 이 페이지를 새로고침하세요.':state.uncertain?'이전 전송 상태 불명 · 순정 기본값 복원 후 잠금 해제 필요':busy?'작업 처리 중…':!connected?'상단의 키보드 연결 버튼을 눌러 USB DEVICE를 선택하세요. 연결하면 동의와 자동 적용이 활성화됩니다.':'연결 완료 · 자동 적용 및 전체 덮어쓰기 동의는 직접 해제할 수 있습니다.';
 $('profileLoad').disabled=$('profileDelete').disabled=busy||stale||!list.value;
 $('reset').disabled=busy||stale||!enabled(selected);$('restoreLast').disabled=busy||stale||!state.last;modbits.forEach(b=>b.disabled=busy||stale||!enabled(selected)||modifier_targets.includes((m[selected]||0)&255));$('apply').disabled=busy||stale||state.uncertain||!connected||!$('baseline').checked;
 $('legacyTrial').hidden=!state.fn_trial;if(state.fn_trial)$('auto').disabled=true;
}
function disarm(){armed=false;lastInArm=false;$('baseline').checked=false}
async function mutate(path,body){const r=await api(path,{...body,revision:state.revision});state=r.state;return r}
function same(){return lastInArm&&state.last&&JSON.stringify(state.last.mapping)===JSON.stringify(draft().mapping)&&JSON.stringify(state.last.layer1)===JSON.stringify(draft().layer1)}
function scheduledSave(){if(busy){saveTimer=setTimeout(scheduledSave,100);return}saveTimer=null;exclusive(async()=>{await saveDraft();if(armed&&connected&&$('baseline').checked&&!same())await apply(true);else status('초안 저장 완료'+(same()?' · 마지막 전송과 동일':' · 장치에는 아직 적용되지 않았습니다.'))})}
function changed(){render();clearTimeout(saveTimer);saveTimer=setTimeout(scheduledSave,450);status(armed?'초안 변경 · 자동 적용 대기 중…':'초안 변경 · 저장 대기 중…')}
async function saveDraft(){await mutate('draft',{profile:clone(draft())})}
async function flush(){if(saveTimer!==null){clearTimeout(saveTimer);saveTimer=null;await saveDraft()}}
async function exclusive(fn){if(busy||stale)return;busy=true;render();try{await fn()}catch(e){disarm();if(e.conflict){stale=true;status(e.message,true)}else{if(e.uncertain)state.uncertain=true;status(e.message,true)}}finally{busy=false;render()}}
async function probe(){if(checking||busy||stale)return;checking=true;const wasConnected=connected;$('probe').disabled=true;try{const r=await api('probe');connected=r.device==='MK84S 연결됨';$('device').textContent=r.device;$('probe').textContent=connected?'연결 해제':'키보드 연결'}catch(e){connected=false;$('device').textContent='WebHID 연결 확인 실패';$('probe').textContent='키보드 연결'}finally{if(!connected&&$('baseline').checked){disarm();status('연결 끊김 · 자동 적용 해제. 재연결 후 다시 확인하세요.',true)}checking=false;if(wasConnected!==connected)render();else $('probe').disabled=busy||stale}}
function arm(){lastInArm=false;if(!state.auto||!$('baseline').checked||!connected||state.uncertain||state.fn_trial)return;armed=confirm('자동 적용을 활성화할까요? 이후 키 변경 시 기본 및 Fn 레이어 전체가 전송됩니다. 순정 앱을 닫고 다른 키보드를 준비하세요.'+' Fn 이동 시 복원할 방법을 확보하세요.');if(!armed)$('baseline').checked=false}
$('probe').onclick=connectDevice;$('baseline').onchange=()=>{armed=false;lastInArm=false;if($('baseline').checked)arm();render()};
$('auto').onchange=()=>{const wanted=$('auto').checked;exclusive(async()=>{armed=false;lastInArm=false;await flush();await mutate('settings',{auto:wanted});if(wanted)arm();status(wanted?(armed?'자동 적용 활성 · 다음 변경부터 전송':'자동 적용 설정 저장 · 전체 덮어쓰기 동의 후 활성화'):'자동 적용 OFF')})};
modbits.forEach(b=>b.onchange=()=>{if(enabled(selected)&&selected in map()){const mods=modbits.reduce((a,c)=>a+(c.checked?Number(c.value):0),0);map()[selected]=(map()[selected]&255)|(mods<<8);changed()}});
$('reset').onclick=()=>{if(!enabled(selected))return;delete map()[selected];syncMods();changed()};$('resetall').onclick=()=>{if(confirm('초안의 모든 키를 기본값으로 돌릴까요?'+(armed?' 자동 적용이 활성 상태입니다.':' 장치에는 아직 적용되지 않습니다.'))){draft().mapping={};draft().layer1={};syncMods();changed()}};
$('resetLayer').onclick=()=>{if(confirm('현재 레이어의 모든 변경을 초기화할까요?'+(armed?' 자동 적용이 활성 상태입니다.':''))){if(layer===0)draft().mapping={};else draft().layer1={};syncMods();changed()}};
for(const n of [0,1])$('layer'+n).onclick=()=>{layer=n;syncMods();render()};
$('export').onclick=()=>{const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([JSON.stringify(draft(),null,2)],{type:'application/json'}));a.download='MK84S_keymap.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)};
function afterLoad(msg){disarm();selected=55;layer=0;syncMods();status(msg+' · 장치 변경 없음')}
$('import').onclick=()=>$('file').click();$('file').onchange=()=>exclusive(async()=>{const f=$('file').files[0];$('file').value='';if(!f)return;if(f.size>65536)throw Error('프로필 파일이 너무 큽니다.');const profile=JSON.parse((await f.text()).replace(/^\uFEFF/,''));await flush();await mutate('draft',{profile});afterLoad('프로필 불러오기 완료')});
$('restoreLast').onclick=()=>exclusive(async()=>{await flush();await mutate('draft',{profile:state.last});afterLoad('마지막 전송 기록을 불러왔습니다.')});
$('profileList').onchange=()=>{profileChoice=$('profileList').value;render()};
$('profileSave').onclick=()=>exclusive(async()=>{const n=prompt('프로필 이름 (1~60자)',profileChoice||'');if(n===null||!n.trim())return;const name=n.trim();const overwrite=Object.hasOwn(state.profiles,name);if(overwrite&&!confirm('기존 프로필을 덮어쓸까요?'))return;const pending=saveTimer!==null;await flush();await mutate('profile',{op:'save',name,profile:clone(draft()),overwrite});profileChoice=name;if(pending&&armed&&connected&&!same())await apply(true);else status('프로필 저장 완료 · '+name)});
$('profileLoad').onclick=()=>exclusive(async()=>{await flush();await mutate('profile',{op:'load',name:profileChoice});afterLoad('프로필 불러오기 완료 · '+profileChoice)});
$('profileDelete').onclick=()=>exclusive(async()=>{if(!confirm('저장 프로필 '+profileChoice+'을 삭제할까요? 현재 초안은 유지됩니다.'))return;const pending=saveTimer!==null;await flush();await mutate('profile',{op:'delete',name:profileChoice});profileChoice='';if(pending&&armed&&connected&&!same())await apply(true);else status('저장 프로필 삭제 완료')});
$('recover').onclick=()=>exclusive(async()=>{if(!confirm('순정 앱에서 모든 설정을 기본값으로 복원하고 앱을 닫았나요?'))return;await flush();await mutate('recover',{restored:true});disarm();status('잠금 해제. 장치 기본값을 확인 후 적용하세요.')});
async function apply(automatic){if(!$('baseline').checked||state.uncertain||!connected)return;if(automatic&&(!armed))return;if(!automatic&&!confirm('기본 및 Fn 레이어 전체을 덮어씁니다. 순정 앱을 닫고 다른 키보드를 준비했나요?'))return;status('전송 중… USB를 뽑거나 브라우저를 닫지 마세요.');try{const r=await mutate('apply',{profile:clone(draft()),confirmed:true,automatic,dedupe:lastInArm});lastInArm=armed;status(r.message)}catch(e){disarm();if(e.conflict)throw e;try{const r=await api('state');state=r.state}catch{state.uncertain=true;stale=true}if(e.uncertain)state.uncertain=true;throw e}}
$('apply').onclick=()=>exclusive(async()=>{await flush();await apply(false)});
window.addEventListener('beforeunload',e=>{if(ready&&(busy||saveTimer!==null)){e.preventDefault();e.returnValue=''}});
function validateStartup(r){
 if(!r||r.api_version!==API_VERSION)throw Error('웹 UI 버전이 일치하지 않습니다. Ctrl+F5로 새로고침하세요.');
 for(const k of ['layout','blocked','verified','targets','experimental_sources','experimental_targets','modifier_targets','native_actions','locked_layer1'])if(!Array.isArray(r[k]))throw Error('웹 설정에 '+k+' 목록이 없습니다. 새로고침하세요.');
 if(!r.state||!r.state.draft||!r.state.draft.mapping||!r.state.draft.layer1||!r.state.profiles||!Number.isInteger(r.state.revision))throw Error('로컬 설정 응답이 올바르지 않습니다. 기존 설정 파일은 변경하지 않았습니다.');
}
(async()=>{try{const data=await Promise.all(['layout.json','native_actions.json','sequences.json'].map(async f=>{const r=await fetch('./'+f,{cache:'no-store'});if(!r.ok)throw Error(f+' 로드 실패');return r.json()}));backend=MK84SWeb.create(MK84SWeb.model(data[0].keys,data[1],data[2]['3']));const r=await api('state');validateStartup(r);
 window.addEventListener('storage',e=>{if(e.key===backend.key||e.key===null){disarm();stale=true;status('다른 탭에서 설정이 변경되었습니다. 새로고침하세요.',true);render()}});
 navigator.hid?.addEventListener('disconnect',()=>{if(!backend.active()){connected=false;disarm();$('device').textContent='장치 미연결';$('probe').textContent='키보드 연결';status('USB 연결 해제 · 자동 적용 중단',true);render()}});
({state,layout,blocked,verified,targets,experimental_sources,experimental_targets,modifier_targets,native_actions,locked_layer1}=r);syncMods();busy=false;render();ready=true;await probe();status(state.uncertain?'이전 전송 상태 불명. 순정 기본값 복원 후 잠금을 해제하세요.':'준비 완료 · 키보드 연결 버튼을 누르세요. 시작 시 자동 전송 없음',state.uncertain);setInterval(probe,2500)}catch(e){ready=false;busy=true;disarm();document.querySelectorAll('button,input,select').forEach(x=>x.disabled=true);$('device').textContent='시작 실패';status('시작 실패: '+e.message,true)}})();
