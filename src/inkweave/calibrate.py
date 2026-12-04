"""Build individual-glyph context and pair gaps from an annotated vector PDF."""
from __future__ import annotations
from collections import defaultdict
import fitz

def black_ink(page):
    return [d for d in page.get_drawings() if d['type']=='f' and d['fill'] and max(d['fill'])<.14]

def calibrate(pdf,annotation):
    glyphs=defaultdict(list)
    pairrows=defaultdict(list)
    joinable=set()
    sequences=set()
    with fitz.open(pdf) as doc:
        pages={}
        for i,row in enumerate(annotation['rows']):
            j=int(row['page'])-1
            if j<0 or j>=len(doc):raise ValueError(f'Invalid page: {j+1}')
            if j not in pages:pages[j]={d['seqno']:d for d in black_ink(doc[j])}
            x_height=float(row['x_height'])
            if x_height<=0:raise ValueError('x_height must be positive')
            k=480/x_height
            for word in row['words']:
                prev=None
                for pos,g in enumerate(word):
                    ch=g['char']
                    if len(ch)!=1 or ch.isspace():raise ValueError('Each annotation must contain one character')
                    ids=g['paths']
                    if not ids:raise ValueError(f'No paths for {ch!r}')
                    if any((j,n) in sequences for n in ids) or len(set(ids))!=len(ids):
                        raise ValueError('Do not assign a drawing to multiple letters')
                    sequences.update((j,n) for n in ids)
                    rec=[pages[j][n] for n in ids]
                    box=fitz.Rect(rec[0]['rect'])
                    for a in rec[1:]:box|=a['rect']
                    if prev is not None:
                        p,pb=prev; pair=p.lower()+ch.lower()
                        pairrows[pair].append([i,round((box.x0-pb.x1)*k,2)])
                        if g.get('joins_previous',False):joinable.add(pair)
                    prev=ch,box
                    base=float(g.get('baseline',row['baseline']))
                    def xy(p):
                        return [round((p.x-box.x0)*k,2),round((base-p.y)*k,2)]
                    ops=[]
                    for a in rec:
                        end=None
                        for kind,*pts in a['items']:
                            if kind not in ('l','c'):
                                raise ValueError('Use vectors made of lines and cubic curves')
                            if end is None or abs(end-pts[0])>.01:
                                if end is not None:ops.append(['closePath',[]])
                                ops.append(['moveTo',[xy(pts[0])]])
                            ops.append(['lineTo' if kind=='l' else 'curveTo',[xy(v) for v in pts[1:]]])
                            end=pts[-1]
                        if end is not None:ops.append(['closePath',[]])
                    glyphs[ch].append(dict(ops=ops,box=[0,round((base-box.y1)*k,2),round(box.width*k,2),round((base-box.y0)*k,2)],
                                           prev=word[pos-1]['char'].lower() if pos else '',
                                           next=word[pos+1]['char'].lower() if pos+1<len(word) else '',row=i))
    return {'version':1,'glyphs':glyphs,'pairrows':pairrows,'joinable':sorted(joinable)}

def ink_map(pdf):
    with fitz.open(pdf) as doc:
        for i,p in enumerate(doc,1):
            yield {'page':i,'paths':[{'id':d['seqno'],'bbox':[round(v,2) for v in d['rect']]} for d in black_ink(p)]}
