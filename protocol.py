"""MK84S two-layer feature report encoder. No firmware updates."""
import json, copy
from pathlib import Path
BASE=Path(__file__).resolve().parent
LAYOUT=json.loads((BASE/'layout.json').read_text(encoding='utf-8'))['keys']
TEMPLATE=json.loads((BASE/'sequences.json').read_text(encoding='utf-8'))['3']
SLOTS={k['key_index'] for k in LAYOUT}
BLOCKED=set(); EXPERIMENTAL_SOURCES=set(); EXPERIMENTAL_TARGETS=set(); VERIFIED={1,55,56,84,91,95,96,98,101,117}
NORMAL_TARGETS={k['hid_code'] for k in LAYOUT if 4<=k['hid_code']<=82}
MODIFIER_TARGETS={k['hid_code'] for k in LAYOUT if 224<=k['hid_code']<=231}
FN=175
NATIVE_ACTIONS=json.loads((BASE/'native_actions.json').read_text(encoding='utf-8'))
NATIVE_CODES={a['code'] for a in NATIVE_ACTIONS if a['assignable']}
LOCKED_LAYER1={a['slot'] for a in NATIVE_ACTIONS if not a['assignable']}
RETIRED_CODES={a['code'] for a in NATIVE_ACTIONS}-NATIVE_CODES
PLAIN_ONLY=MODIFIER_TARGETS|{FN}|NATIVE_CODES
TARGETS=NORMAL_TARGETS|PLAIN_ONLY
MODIFIERS=((1,'Ctrl'),(2,'Shift'),(4,'Alt'),(8,'Win'))
# Retained solely to recognize a previous version's pending trial on migration.
FN_TRIALS={'fn_source':(4,14,96,65),'fn_target':(4,14,55,175),'secondary_a':(21,31,56,66),'secondary_caps':(21,31,55,67)}
def assignment(code,mods=0):
    if type(code) is not int or code not in TARGETS or type(mods) is not int or not 0<=mods<=15 or (code in PLAIN_ONLY and mods):
        raise ValueError('Unsupported key or modifier mask')
    return code | (mods<<8)
def unpack(value):
    if type(value) is not int or not 0<=value<=0xfff:raise ValueError('Invalid assignment')
    code,mods=value&255,value>>8;assignment(code,mods);return code,mods

def has_native(mapping,layer1):
    return any((v&255) in NATIVE_CODES for m in (mapping,layer1) for v in m.values())

def build(mapping,layer1=None):
    seq=copy.deepcopy(TEMPLATE)
    for start,ack_index,layer in ((4,14,mapping),(21,31,{} if layer1 is None else layer1)):
        if not isinstance(layer,dict):raise ValueError('Invalid layer')
        raw=bytearray(b''.join(bytes.fromhex(x['hex'])[1:] for x in seq[start:start+9]))
        assert len(raw)==576 and raw[-2:]==b'\xaa\x55'
        for idx,value in layer.items():
            if type(idx) is not int or idx not in SLOTS:raise ValueError(f'Unknown source {idx}')
            if start==21 and idx in LOCKED_LAYER1:raise ValueError(f'Layer 1 슬롯 {idx}: 순정 기능 고정 (편집 불가)')
            code,mods=unpack(value);raw[idx*4:idx*4+4]=bytes([2,mods,code,0])
        for j in range(9):seq[start+j]['hex']=(b'\0'+raw[j*64:(j+1)*64]).hex(' ')
        ack=bytearray.fromhex(seq[ack_index]['hex']);ack[5:7]=sum(raw).to_bytes(2,'little');seq[ack_index]['hex']=ack.hex(' ')
    return seq
