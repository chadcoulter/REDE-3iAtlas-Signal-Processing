"""Resolve through annulus: experimental integer signal state parser."""
from dataclasses import dataclass, asdict
import argparse, csv, json
VALUES = list(zip([900,800,700,600,500,400,300,200,100,90,80,70,60,50,40,30,20,10,9,8,7,6,5,4,3,2,1], 'ϠΩΨΧΦΥΤΣΡϞΠΟΞΝΜΛΚΙΘΗΖϚΕΔΓΒΑ'))
LOOKUP = {g:v for v,g in VALUES}

def decode(text):
    return sum(sum(LOOKUP[c] for c in group.strip() if c != '0') * 1000**p for p,group in enumerate(reversed(text.split('|'))))

@dataclass(frozen=True)
class Component:
    glyph: str
    value: int
    group: int
    @property
    def constituent(self): return self.value * 1000**self.group
    @property
    def hidden(self): return self.constituent << self.value

def components(n):
    groups=[]
    p=0
    while n:
        n,g=divmod(n,1000)
        group=[]
        for v,k in VALUES:
            count,g=divmod(g,v)
            group.extend(Component(k,v,p) for _ in range(count))
        groups.append(group)
        p+=1
    return tuple(c for group in reversed(groups) for c in group)

def gematria(n):
    if not n: return '0'
    cs=components(n)
    return ' | '.join(''.join(c.glyph for c in cs if c.group==p) or '0' for p in range(max(c.group for c in cs),-1,-1))

@dataclass(frozen=True)
class Annulus:
    depth: int
    source: int
    exponent: int
    observable: int
    remainder: int
    observable_gematria: str
    hidden_gematria: str
    constituents: tuple
    hidden_state: int

@dataclass(frozen=True)
class State:
    source: int
    layers: tuple
    core: int
    def reconstruct(self): return self.core + sum(a.observable for a in self.layers)
    def validate(self):
        r=self.source
        for a in self.layers:
            if a.source != r or a.observable != 1<<a.exponent or a.observable != 1<<(r.bit_length()-1): return False
            if r-a.observable != a.remainder: return False
            if sum(c.constituent for c in a.constituents)!=a.remainder: return False
            if sum(c.hidden for c in a.constituents)!=a.hidden_state: return False
            r=a.remainder
        return r==self.core and 0<=r<4 and self.reconstruct()==self.source

def resolve(n):
    if not isinstance(n,int) or n<0: raise ValueError('Expected nonnegative integer')
    r=n; layers=[]
    while r>=4:
        exponent=r.bit_length()-1; c=1<<exponent; rem=r-c
        cs=components(rem)
        layers.append(Annulus(len(layers),r,exponent,c,rem,gematria(c),gematria(rem).lower(),cs,sum(x.hidden for x in cs)))
        r=rem
    return State(n,tuple(layers),r)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('input',help='Existing streams CSV'); p.add_argument('output',help='Output JSONL'); args=p.parse_args()
    count=layers=0
    with open(args.input,encoding='utf-8-sig') as f,open(args.output,'w',encoding='utf-8') as out:
        for row in csv.DictReader(f):
            for field,encoded in [('rounded_integer','gematria'),('band_sum_integer','band_sum_gematria')]:
                n=int(row[field]); assert decode(row[encoded])==n
                state=resolve(n); assert state.validate()
                record={'frame':int(row['frame']),'stream_id':row['stream_id'],'field':field,'encoded':row[encoded],'state':asdict(state)}
                out.write(json.dumps(record,ensure_ascii=False)+'\n'); count+=1; layers+=len(state.layers)
    print(json.dumps({'states':count,'annuli':layers,'validated':count}))
if __name__=='__main__': main()
