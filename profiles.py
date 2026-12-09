"""Local two-layer profiles, backwards-compatible with versions 1–3."""
import json, os, tempfile
from pathlib import Path
from protocol import build
FORMAT='mk84s-local-keymap'; VERSION=5

def encode(mapping,layer1=None):
    layer1={} if layer1 is None else layer1
    build(mapping,layer1)
    return {'format':FORMAT,'version':VERSION,'model':'MK84S','vid':'05AC','pid':'024F','secondary_block':'fn_layer',
            'mapping':{str(k):v for k,v in sorted(mapping.items())},'layer1':{str(k):v for k,v in sorted(layer1.items())}}

def decode(data, *, migrate=False):
    if not isinstance(data,dict) or any(data.get(k)!=v for k,v in {'format':FORMAT,'model':'MK84S','vid':'05AC','pid':'024F'}.items()):raise ValueError('Not a supported MK84S local profile.')
    version=data.get('version')
    if type(version) is not int or version not in (1,2,3,4,5):raise ValueError('Unsupported profile version.')
    if version<4:
        if data.get('secondary_block')!='captured_defaults' or type(data.get('experimental')) is not bool or 'layer1' in data:raise ValueError('Invalid legacy profile')
    elif data.get('secondary_block')!='fn_layer' or not isinstance(data.get('layer1'),dict):raise ValueError('Invalid Fn layer')
    def parse(obj):
        if not isinstance(obj,dict):raise ValueError('Invalid mapping')
        result={}
        for k,v in obj.items():
            if not isinstance(k,str) or not k.isascii() or not k.isdecimal() or len(k)>3 or str(int(k))!=k or type(v) is not int:raise ValueError('Invalid mapping entry.')
            if version==1 and not 0<=v<=255:raise ValueError('Version 1 profiles cannot contain modifiers.')
            result[int(k)]=v
        return result
    m,l=parse(data.get('mapping')),parse(data.get('layer1',{}))
    if migrate:
        from protocol import LOCKED_LAYER1, RETIRED_CODES, SLOTS
        # Only remove known retired plain actions or locked slots. Reject malformed entries.
        for layer,locked in ((m,set()),(l,LOCKED_LAYER1)):
            for k,v in list(layer.items()):
                if k in SLOTS and (v in RETIRED_CODES or k in locked):
                    if v not in RETIRED_CODES:
                        from protocol import unpack
                        unpack(v)
                    del layer[k]
    build(m,l)
    from protocol import has_native
    if version<5 and has_native(m,l):raise ValueError('Native actions require profile version 5')
    return m,l

def load(path):
    path=Path(path)
    if path.stat().st_size>65536:raise ValueError('Profile too large.')
    return decode(json.loads(path.read_text(encoding='utf-8-sig')))

def save(path,mapping,layer1=None):
    path=Path(path);data=encode(mapping,layer1);tmp=None
    try:
        with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=path.parent,delete=False) as f:
            tmp=Path(f.name);json.dump(data,f,indent=2);f.write('\n')
        os.replace(tmp,path)
    finally:
        if tmp is not None and tmp.exists():tmp.unlink()
