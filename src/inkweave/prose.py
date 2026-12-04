"""Recompose prose from individual Cyrillic glyphs of the letter-sheet OTF."""
import math,random,hashlib,json,statistics,re,os
from .ink_measure import data as measure_ink
from collections import defaultdict, Counter
from pathlib import Path
from fontTools.ttLib import TTFont
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.boundsPen import BoundsPen
from functools import lru_cache

glyphs={}
cmap={}
alph='абвгдеёжзийклмнопрстуфхцчшщъыьэюя'
counts=Counter()
fingerprints=defaultdict(set)
duplicates=Counter()
joins=Counter()

@lru_cache(maxsize=256)
def glyph(ch):
    g=glyphs[cmap[ord(ch)]]; pen=DecomposingRecordingPen(glyphs);g.draw(pen)
    b=BoundsPen(None);g.draw(b)
    if not b.bounds or not pen.value:
        raise ValueError(f'No printable outline for {ch!r}')
    scale=1000/em
    ops=[(k,tuple((x*scale,y*scale) for x,y in pts)) for k,pts in pen.value]
    if any(k not in ('moveTo','lineTo','curveTo','closePath') for k,_ in ops):
        from fontTools.pens.qu2cuPen import Qu2CuPen
        cubic=DecomposingRecordingPen(glyphs)
        g.draw(Qu2CuPen(cubic,max_err=1.0,all_cubic=True))
        ops=[(k,tuple((x*scale,y*scale) for x,y in pts)) for k,pts in cubic.value]
    return ops,tuple(v*scale for v in b.bounds)

native={'glyphs':{},'pairrows':{}}
measured={}
joinable=set()
smooth_out='адиклмуцчшщья'
smooth_in='адиклмнопрстуцчшьэя'
joined_new=set()
native_usage=Counter()
chosen_shapes={}
ink_records=[]
mode='B'
heldout=None
def configure(choice,exclude=None):
    global mode,heldout,measured
    mode,heldout=choice,exclude
    measured={}
    for k,data in native['pairrows'].items():
        v=[x for row,x in data if row!=exclude]
        if v:measured[k]=statistics.median(v)
def load(font_path,context=None,style='B',title_spans=()):
    global glyphs,cmap,native,joinable,em,replay_titles
    font=TTFont(font_path)
    glyphs=font.getGlyphSet()
    cmap=font.getBestCmap()
    em=font['head'].unitsPerEm
    replay_titles=set(title_spans)
    glyph.cache_clear()
    native=context or {'glyphs':{},'pairrows':{}}
    joinable=set(native.get('joinable',[]))
    for obj in (counts, fingerprints, duplicates, joins, native_usage, chosen_shapes, joined_new, ink_records):
        obj.clear()
    configure(style)


def close_neighbor(left,right,ls,rs,rng,maxdist):
    a0=max(p[0] for p in left)
    b0=min(p[0] for p in right)
    a=[t for t in left if t[0]>a0-75 and (-18<t[1]<465)]
    b=[t for t in right if t[0]<b0+70 and (-18<t[1]<465)]
    best=None
    for p in a:
        for q in b:
            dx=q[0]-p[0];dy=q[1]-p[1]
            if 6<dx<maxdist and abs(dy)<56:
                cost=math.hypot(dx,dy*1.65)
                if cost<maxdist and (best is None or cost<best[0]):best=(cost,p,q)
    if not best:return None
    _,a,b=best
    dx=b[0]-a[0];dy=b[1]-a[1]
    return a,(a[0]+.37*dx,a[1]+.28*dy),(a[0]+.70*dx,a[1]+.74*dy),b

def compose(text,ident,size,width,height_above,height_below,color='#242c44'):
    seed=hashlib.blake2b((str(ident)+'|'+text).encode(),digest_size=12).digest()
    rng=random.Random(seed)
    spacing=random.Random(seed+b'geometry spacing')
    linking=random.Random(seed+b'link')

    rows=[]; curves=[]; x=0.; base=0.; previous=None; last=''
    flow=rng.uniform(-.053,.040)
    phase=rng.uniform(0,math.tau)
    width_drive=rng.uniform(.96,1.07)
    source_row=None
    pos=0
    word_gap=spacing.uniform(340,505) if mode=='B' else spacing.uniform(295,470) if mode=='C' else spacing.uniform(375,510)
    sample_count=0
    for i,c in enumerate(text):
        if c.isspace():
            x+=word_gap*spacing.uniform(.85,1.18); previous=None; last=''; source_row=None;pos=0
            flow=rng.uniform(-.052,.052);width_drive=rng.uniform(.94,1.06);continue
        if ord(c) not in cmap:raise ValueError(f'Missing profile glyph {c!r}')
        design={'ш':'Ш','т':'Т'}.get(c,c) if str(ident) in replay_titles else c
        options=[q for q in native['glyphs'].get(c,[]) if q['row']!=source_row and (heldout is None or q['row']!=heldout)]
        after=text[i+1:i+2].lower().strip()
        before=last.lower()
        choices=[(rng.uniform(0,.92)+.49*(q['prev']==before)+.52*(q['next']==after)+.12*(q['row']>0),q) for q in options]
        rank,opt=max(choices,key=lambda a:a[0]) if choices else (0,None)
        if opt and ((rank>.61 and rng.random()<.92) or rng.random()<.64):
            ops,box=opt['ops'],opt['box']; source_row=opt['row']
            native_usage[c]+=1;sample_count+=1
        else:
            ops,box=glyph(design); source_row=None;opt=None
        l,b,r,t=box; w=r-l
        alpha=c.lower() in alph
        xx=width_drive*rng.uniform(.91,1.08) if alpha else rng.uniform(.96,1.04)
        yy=rng.uniform(.945,1.058) if alpha else rng.uniform(.974,1.03)
        skew=rng.uniform(-.045,.055)
        bowl=rng.uniform(-.13,.14)
        phi=rng.uniform(0,math.tau)
        mw=rng.uniform(8,21) if alpha else 5
        mh=rng.uniform(7,23) if alpha else 5
        pos+=1
        if mode=='A':
            base=max(-29,min(29,base*.44+rng.uniform(-19,18)+flow*80))
        elif mode=='B':
            base=max(-60,min(59,base*.81+rng.uniform(-11,11)+flow*200+8*math.sin(phase+pos*.61)))
        else:
            base=max(-76,min(72,base*.85+rng.uniform(-17,17)+flow*255+14*math.sin(phase+pos*.64)))
        def local(p):
            k,y=p
            v=min(1.,max(0., y/max(t,110)))
            edge=(k-l)/max(50,w)-.5
            z=math.sin(math.pi*v)
            u=(k-l)*xx+skew*y+bowl*w*edge*z+mw*z*math.sin(3.2*v+phi)
            h=y*yy+mh*z*math.sin(4.1*edge+phi)+base
            if opt is None and design!=c and c in 'шт':h*=.76
            if opt is None and c in 'ру' and h<0:h*=1.17
            return u,h
        warped=[(typ,tuple(local(p) for p in pts)) for typ,pts in ops]
        pts0=[p for _,seq in warped for p in seq]
        lo=min(p[0] for p in pts0); hi=max(p[0] for p in pts0)
        if alpha:
            form=tuple((typ,tuple((round(a-lo),round(y-base)) for a,y in pp)) for typ,pp in warped)
            fp=hashlib.blake2b(repr(form).encode(),digest_size=12).digest()
            if fp in fingerprints[c]:duplicates[c]+=1
            fingerprints[c].add(fp);counts[c]+=1
        pair=last.lower()+c.lower()
        if previous is None:gap=0
        elif alpha and last.lower() in alph:
            if pair in measured:
                center=max(-125,min(107,measured[pair]))
                gap=center*.83+spacing.uniform(-13,15)
            elif mode=='A':gap=spacing.uniform(14,62)
            elif last.isupper():
                gap=spacing.uniform(20,66)
            elif last.lower() in smooth_out and c in smooth_in:
                gap=spacing.uniform(-31,34) if mode=='B' else spacing.uniform(-54,18)
            elif last.lower() in 'оебвсхтьз' and c in 'аовиенклм':
                gap=spacing.uniform(8,51)
            else:gap=spacing.uniform(27,73)
        else:gap=spacing.uniform(27,64)
        if mode=='C' and previous is not None and alpha and last.lower() in alph:
            gap-=spacing.uniform(1,22)
        if c in '.,:;)' or last=='(':gap*=.54
        if not alpha:gap*=.82
        x+=gap
        moved=[(typ,tuple((a+x-lo,y) for a,y in pp)) for typ,pp in warped]
        pts=[]; start=None
        for typ,pp in moved:
            if typ=='moveTo':start=pp[0];pts.append(start)
            elif typ=='lineTo':
                if start is not None:
                    pts.extend(tuple(start[j]*(1-v/6)+pp[0][j]*v/6 for j in (0,1)) for v in range(1,7))
                start=pp[0]
            elif typ=='curveTo':
                if start is not None:
                    for k in range(1,11):
                        v=k/10;u=1-v
                        pts.append(tuple(start[j]*u**3+3*pp[0][j]*u*u*v+3*pp[1][j]*u*v*v+pp[2][j]*v**3 for j in (0,1)))
                start=pp[-1]
        if alpha and previous and last.lower() in alph:
            observed=pair in joinable and pair in measured
            extrap=pair not in measured and last.lower() in smooth_out and c in smooth_in
            allow=(observed and mode!='A') or (mode=='A' and observed and measured[pair]<0 and linking.random()<.68)
            allow=allow or (mode=='B' and extrap and linking.random()<.55)
            allow=allow or (mode=='C' and (extrap or -12<measured.get(pair,200)<65) and linking.random()<.82)
            if allow:
                lim={'A':47,'B':67 if observed else 52,'C':91 if observed else 81}[mode]
                link=close_neighbor(previous,pts,last,c,linking,lim)
                if link:
                    curves.append(link);joins[pair]+=1
                    if extrap:joined_new.add(pair)
        old_weight=rng.uniform(4.5,10.5)
        wt=old_weight
        if alpha:
            q25,q50,q75=measure_ink(ops)
            effective=(xx+yy)/2
            q25*=effective;q50*=effective
            # Add less to already-dark shapes. A floor only on the lightest
            # contour sections leaves the font's measured pressure texture intact.
            target=28.7+.35*(old_weight-7.5)+2.2*math.sin(phase+.66*pos)
            wt=max(1.7,min(28.0,max(target-q50,21.5-q25)))
            ink_records.append((c,float(q50+old_weight),float(q50+wt),float(wt-old_weight)))
        rows.append((c,moved,wt))
        x+=hi-lo; previous=pts;last=c
    chosen_shapes[ident]=sample_count
    if not rows:return [],0.0,0.0,0.0
    abspts=[(a,b) for _,ops,_ in rows for _,ps in ops for a,b in ps]
    usedw=max(a for a,b in abspts); top=max(b for a,b in abspts); bottom=-min(b for a,b in abspts)
    nominal=size*.00099
    sx=min(nominal,max(.1,width-2.6)/max(usedw,1))
    sy=min(nominal,(height_above-.40)/max(top,1),(height_below-.28)/bottom if bottom>5 and height_below>.32 else nominal)
    sy=max(sy,nominal*.78)
    # A scarcely descending mark can stand a fraction below the prior neural ink box.
    def xy(p):
        return f'{p[0]*sx+.85:.3f} {-p[1]*sy:.3f}'
    ls=[]
    for a,b,c,d in curves:
        ls.append(f'<path d="M{xy(a)} C{xy(b)} {xy(c)} {xy(d)}" fill="none" stroke="{color}" stroke-width="{(.45 if mode=='A' else .52 if mode=='B' else .61)*size/26.4:.3f}" stroke-linecap="round"/>')
    for ch,ops,wt in rows:
        d=[]
        for typ,pp in ops:
            if typ=='closePath':d.append('Z')
            else:d.append({'moveTo':'M','lineTo':'L','curveTo':'C'}[typ]+' '.join(map(xy,pp)))
        ls.append(f'<path d="{" ".join(d)}" fill="{color}" stroke="{color}" stroke-width="{wt*sy:.3f}" stroke-linejoin="round"/>')
    return [(color,'<g>'+''.join(ls)+'</g>')], usedw*sx+2.6, max(0,top*sy)+.55, max(0,bottom*sy)+.55
