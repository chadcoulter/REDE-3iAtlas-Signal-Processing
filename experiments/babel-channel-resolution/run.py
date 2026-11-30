"""Lossless fixed-width per-source-cell Babel permutation experiment."""
import hashlib,json,math
from pathlib import Path
from annulus_state_parser import resolve
from functools import lru_cache
ROOT=Path(__file__).resolve().parent
ALPHA='abcdefghijklmnopqrstuvwxyz.,!?- '
BLOCK=120
def text(n,w):
    return ''.join(ALPHA[(n>>(5*i))&31] for i in range(w-1,-1,-1))
def number(s):
    n=0
    for c in s:n=n*32+ALPHA.index(c)
    return n
def reverse_bits(n,b):
    return int(f'{n:0{b}b}'[::-1],2)
def undo_xor(y,shift,b,left):
    x=y;mask=(1<<b)-1
    for _ in range((b-1)//shift):
        x=y^(((x<<shift)&mask) if left else (x>>shift))
    return x
@lru_cache(None)
def params(b):
    # Explicit scaled experimental parameters, not the original library constants.
    m=(1<<b)-1
    c=int.from_bytes(hashlib.shake_256(b'REDSigma Babel multiplication v1').digest((b+7)//8),'big')%m
    while math.gcd(c,m)!=1:c=(c+1)%m
    return m,c,pow(c,-1,m)
def transform(n,b,algorithm,inverse):
    mask=(1<<b)-1
    if algorithm=='modular':
        m,c,i=params(b)
        return n if n==m else n*(i if inverse else c)%m
    # Full-period LCG on power-of-two domain; scaled tempering; all operations bijective.
    a=1664525;c=1013904223
    shifts=[(max(1,round(b*k/32)),left) for k,left in [(11,False),(7,True),(15,True),(18,False)]]
    if inverse:
        for s,left in reversed(shifts):n=undo_xor(n,s,b,left)
        return ((n-c)*pow(a,-1,1<<b))&mask
    n=(a*n+c)&mask
    for s,left in shifts:n^=((n<<s)&mask) if left else n>>s
    return n
def write_group(path,streams,w,meta):
    path.mkdir(parents=True,exist_ok=True)
    for i,s in enumerate(streams,1):
        (path/f'channel{i}.txt').write_bytes(s.encode('utf-8'))
    # Do not split a source cell across blocks; 120 is a target width.
    step=max(w,(BLOCK//w)*w)
    blocks=['\n'.join(s[i:i+step] for s in streams) for i in range(0,len(streams[0]),step)]
    stacked='\n\n'.join(blocks)+'\n\n'
    (path/'stacked.txt').write_bytes(stacked.encode())
    lines=stacked.splitlines()
    for j,s in enumerate(streams):assert ''.join(lines[j::5])==s
    meta.update(width=w,block_width=step,source_cells=len(streams[0])//w,sha256=[hashlib.sha256(s.encode()).hexdigest() for s in streams])
    (path/'mapping.json').write_text(json.dumps(meta,indent=2))
def main():
    lanes=json.loads((ROOT/'source.json').read_text())
    assert len(lanes)==4 and all(len(x)==1800 for x in lanes)
    states=[[resolve(n) for n in lane] for lane in lanes]
    assert all(s.validate() for lane in states for s in lane)
    reps={'raw':lanes,'outer_class':[[s.layers[0].observable if s.layers else 0 for s in lane] for lane in states],
          'remainder':[[s.layers[0].remainder if s.layers else s.core for s in lane] for lane in states],
          'hidden':[[s.layers[0].hidden_state if s.layers else 0 for s in lane] for lane in states]}
    # Preserve every annulus in a separate exact ledger.
    with (ROOT/'annuli.jsonl').open('w') as f:
        for ch,lane in enumerate(states,1):
            for pos,s in enumerate(lane):
                f.write(json.dumps({'channel':ch,'position':pos,'source':s.source,'core':s.core,'layers':[{'class':a.observable,'remainder':a.remainder,'hidden':str(a.hidden_state),'glyphs':a.hidden_gematria} for a in s.layers]},ensure_ascii=False)+'\n')
    groups=checks=0
    for rep,values in reps.items():
        w=max(1,(max(n.bit_length() for lane in values for n in lane)+4)//5);b=w*5
        for orientation in ('original','backwards','inverted','both'):
            oriented=[list(reversed(lane)) if orientation in ('backwards','both') else lane[:] for lane in values]
            if orientation in ('inverted','both'):oriented=[[reverse_bits(n,b) for n in lane] for lane in oriented]
            for algo,direction in [('raw','identity')]+[(a,d) for a in ('modular','lcg_xor') for d in ('forward','inverse')]:
                streams=[]
                for lane in oriented:
                    output=[n if algo=='raw' else transform(n,b,algo,direction=='inverse') for n in lane]
                    if algo!='raw':
                        assert all(transform(v,b,algo,direction!='inverse')==n for n,v in zip(lane,output))
                        checks+=len(lane)
                    s=''.join(text(n,w) for n in output)
                    assert all(number(s[i*w:(i+1)*w])==n for i,n in enumerate(output))
                    streams.append(s)
                path=ROOT/'output'/rep/orientation/(algo+'_'+direction)
                write_group(path,streams,w,{'representation':rep,'orientation':orientation,'algorithm':algo,'direction':direction,'parameters':'scaled-v1','source_position':'1799-i' if orientation in ('backwards','both') else 'i','bit_reversal':orientation in ('inverted','both')})
                groups+=1
    (ROOT/'validation.json').write_text(json.dumps({'groups':groups,'inverse_checks':checks,'source_cells':7200,'status':'passed'},indent=2))
if __name__=='__main__':main()
