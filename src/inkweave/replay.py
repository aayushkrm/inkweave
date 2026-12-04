"""Replay a frozen paragraph layout without generating neural strokes again."""
from pathlib import Path
import re,collections,math,json,hashlib
from penpad import Notebook,register_font,layout,fonts,hand
from penpad.layout import Item,Row,parse
from penpad.latex import latex_to_markup
from penpad.document import inline
from . import prose
from .layout import bundled_font

def metrics_item(metrics,size,available):
    width,y0,y1,base,ref=map(float,metrics)
    scale=min(size*.555/ref,(available-8)/max(.01,width),size*1.25/max(.01,y1-y0))
    a=Item()
    a.w=width*scale+2.6
    a.asc=max(0,(base-y0)*scale)+.45
    a.desc=max(0,(y1-base)*scale)+.45
    return a

def lettergap(w):
    a=Item();a.w=w
    return a

def replay(bundle,output):
    bundle=Path(bundle)
    def read(name):
        return json.loads((bundle/name).read_text(encoding='utf-8'))
    data=(bundle/'document.md').read_bytes()
    recipe=read('layout.json')
    if recipe.get('version')!=1:
        raise ValueError('Expected a version 1 replay layout')
    if recipe.get('source_sha256') and hashlib.sha256(data).hexdigest()!=recipe['source_sha256']:
        raise ValueError('document.md does not match the layout manifest')
    source_text=data.decode('utf-8')
    base=bundle/'letters.otf'
    math_path=bundle/'math.otf'
    variants=read('math-variants.json') if (bundle/'math-variants.json').exists() else {}
    context=read('context.json') if (bundle/'context.json').exists() else None
    prose.load(base if base.exists() else bundled_font(),context,recipe.get('style','B'),recipe.get('title_spans',[]))
    old_op,old_write,old_deform=hand.Hand._render_ops,hand.Hand.write,hand.Hand._deform_ops
    old_drawn,old_fallback=layout.DRAWN,fonts.FALLBACKS
    try:
        return _render(source_text,recipe,math_path if math_path.exists() else bundled_font(),variants,output)
    finally:
        hand.Hand._render_ops=staticmethod(old_op)
        hand.Hand.write=old_write
        hand.Hand._deform_ops=old_deform
        layout.DRAWN,fonts.FALLBACKS=old_drawn,old_fallback

def _render(source_text,recipe,math_path,variants,output):
    ru='абвгдеёжзийклмнопрстуфхцчшщъыьэюя'
    join_count=[0,0]
    render_op=hand.Hand._render_ops
    original_write=hand.Hand.write
    register_font('SampleHand',str(math_path))
    fonts.FALLBACKS=('Bad Script','Caveat','Virgil','Mynerve')
    layout.DRAWN=layout.DRAWN-frozenset(c for c in layout.DRAWN if fonts.has('SampleHand',c))
    available_shapes=variants
    drawn_shapes=collections.Counter()
    outline_hashes=collections.defaultdict(set)
    outline_collisions=collections.Counter()
    last_shape_position=collections.defaultdict(list)
    def coherent(self,font,ch,vr,noise):
        source_ch=ch
        if font=='SampleHand' and ch in available_shapes:
            possibilities=[ch]+available_shapes[ch]
            recent=getattr(self,'recent_outline',{})
            seen=recent.get(ch,[])
            pool=[p for p in possibilities if p not in seen[-5:]] or [p for p in possibilities if p not in seen[-2:]] or [p for p in possibilities if p not in seen[-1:]] or possibilities
            source_ch=self.rng.choice(pool)
            recent[ch]=(seen+[source_ch])[-5:]
            self.recent_outline=recent
            drawn_shapes[(ch,source_ch)]+=1
        rec=fonts.outline(font,source_ch)
        if rec is None:return None,0
        ops,adv=rec; u=fonts.units_per_em(font); r=self.rng
        russ=ch.lower() in ru and getattr(self,'linked_run',False)
        squeeze=vr.uniform(.94,1.015) if russ else 1
        ax=u*noise*vr.uniform(.53,1.27); ay=u*noise*vr.uniform(.47,1.19)
        f=[vr.uniform(0,2*math.pi)+r.uniform(-.45,.45) for _ in range(4)]
        w=[vr.uniform(1.7,3.8) for _ in range(4)]
        def fxy(p):
            if p is None:return None
            x,y=p
            return (squeeze*x+ax*(math.sin(w[0]*y/u+f[0])+.45*math.sin(w[1]*x/u+f[1])),
                    y+ay*(math.sin(w[2]*x/u+f[2])+.42*math.sin(w[3]*y/u+f[3])))
        warped=[(op,tuple(fxy(q) for q in args)) for op,args in ops]
        if font=='SampleHand' and ch in available_shapes:
            pts=[p for _,args in warped for p in args if p is not None]
            if pts:
                x0=min(t[0] for t in pts);y0=min(t[1] for t in pts)
                vec=[(op,tuple((round(p[0]-x0,0),round(p[1]-y0,0)) if p is not None else None for p in args)) for op,args in warped]
                key=hashlib.blake2b(repr(vec).encode(),digest_size=16).digest()
                if key in outline_hashes[ch]:outline_collisions[ch]+=1
                outline_hashes[ch].add(key)
        return warped,adv*squeeze-(u*.022 if russ else 0)
    def contour_trace(ops,mat):
        out=[]
        prev=start=None
        for op,args in ops:
            if op=='moveTo':prev=start=args[0]; out.append(prev);continue
            if prev is None:continue
            if op=='curveTo':
                a,b,c=args
                for k in range(1,8):
                    t=k/7; u=1-t
                    out.append(tuple(u**3*prev[i]+3*t*u*u*a[i]+3*t*t*u*b[i]+t**3*c[i] for i in [0,1]))
                prev=c
            elif op=='lineTo':
                a=args[0]
                for k in range(1,5):
                    t=k/4
                    out.append(tuple((1-t)*prev[i]+t*a[i] for i in [0,1]))
                prev=a
            elif op in ('closePath','endPath'):
                prev=start if op=='closePath' else None
        return [hand._xform_pt(mat,q) for q in out]
    def glyph_render(ops,mat,stroke_px=0):
        if hand_pass[0] is not None:
            hand_pass[0].append((ops,mat))
        return render_op(ops,mat,0.0)
    hand_pass=[None]
    # These are pen lifts in the original sample, plus letters with shapes that tend
    # to close up when the join is forced. Most other groups use a low sweeping join.
    def joining_curve(L,R,ch1,ch2,size,y,r):
        a=contour_trace(*L); b=contour_trace(*R)
        if not a or not b:return ''
        edge1=max(j[0] for j in a); edge2=min(j[0] for j in b)
        if not (-.07*size<edge2-edge1<.27*size):return ''
        h1=.24 if ch1.lower() in 'овъьюф' else .095
        h2=.23 if ch2 in 'оасэдя' else (.27 if ch2 in 'еб' else .12)
        d1=y-size*(h1+r.uniform(-.04,.04)); d2=y-size*(h2+r.uniform(-.04,.04))
        shortlist=lambda arr,edge,d,side:sorted([p for p in arr if abs(p[0]-edge)<size*.16 and y-.55*size < p[1] < y+.05*size], key=lambda p: abs(p[0]-edge)*.6+abs(p[1]-d))[:18]
        aa=shortlist(a,edge1,d1,1); bb=shortlist(b,edge2,d2,-1)
        pairs=[]
        for p in aa:
            for q in bb:
                dx=q[0]-p[0];dy=q[1]-p[1]
                if dx<.027*size or dx>.31*size or abs(dy)>.29*size:continue
                score=.54*(abs(p[0]-edge1)+abs(q[0]-edge2))+ .70*(abs(p[1]-d1)+abs(q[1]-d2))+.28*abs(dy)+.22*dx
                if dy>0:score+=dy*.35
                pairs.append((score,p,q))
        if not pairs:return ''
        _,p,q=min(pairs,key=lambda v:v[0]); dx=q[0]-p[0]
        c1=(p[0]+dx*r.uniform(.29,.48),p[1]+min(dx*.48,size*.08)*r.uniform(.40,1.15))
        c2=(q[0]-dx*r.uniform(.19,.42),q[1]+min(dx*.64,size*.10)*r.uniform(.40,1.12))
        return 'M%.2f %.2f C%.2f %.2f %.2f %.2f %.2f %.2f'%(*p,*c1,*c2,*q)
    def cursive_write(self,x,y,s,color,size=18,anchor='start'):
        has_ru=any(c.lower() in ru for c in s)
        prior=self.style
        self.linked_run=has_ru
        if has_ru:
            self.style={**prior,'slant':3.3,'jitter':.40,'looseness':.33,'tone_variation':.032}
            self.rng.random()
        captured=[] if has_ru else None
        hand_pass[0]=captured
        try: svg,advance=original_write(self,x,y,s,color,size,anchor)
        finally:
            hand_pass[0]=None
            self.linked_run=False
            self.style=prior
        width=min(.50,max(.17,size*.0092))
        svg=re.sub(r'fill="(#[0-9a-fA-F]{6})"',lambda m: m[0]+' stroke="'+m[1]+f'" stroke-width="{width:.3f}" stroke-linejoin="round"',svg)
        if captured is None:return svg,advance
        supported=[(i,ch) for i,ch in enumerate(s) if ch not in hand.SPACES and self._pick_font(s,i) is not None]
        if len(captured)!=len(supported):return svg,advance
        joins=[]
        for ((i,ch),L),((j,nxt),R) in zip(zip(supported,captured),zip(supported[1:],captured[1:])):
            if j!=i+1 or ch.lower() not in ru or nxt not in ru:continue
            join_count[1]+=1
            # A few natural pen lifts, not a joined line through every letter.
            if (ch.isupper() and ch not in 'АОСвФ') or self.rng.random()<.073:continue
            path=joining_curve(L,R,ch,nxt,size,y,self.rng)
            if path:
                join_count[0]+=1
                jwidth=size*self.rng.uniform(.013,.019)
                joins.append(f'<path d="{path}" fill="none" stroke="{color}" stroke-width="{jwidth:.3f}" stroke-linecap="round"/>')
        return '<g>'+''.join(joins)+svg+'</g>',advance
    hand.Hand._deform_ops=coherent
    hand.Hand._render_ops=staticmethod(glyph_render)
    hand.Hand.write=cursive_write

    style=dict(font='SampleHand', greek_font='SampleHand', pinned={}, isolated={}, isolated_font=None, alternates=[],
        pressure=.72, pen_width=.034, glyph_noise=.0175, digit_noise=1.35, instance_noise=.68,
        allographs=11, digit_allographs=10, jitter=.57, looseness=.54, baseline_jitter=.028,
        tone_variation=.08, crossed_seven=False, margin_jitter=4.5, slant=.4)
    nb=Notebook(paper='a4-grid',style='casual',seed=recipe.get('seed',617),accent='#242c44',title=recipe.get('title','Inkweave replay'),**style)
    nb.size*=.81
    source=source_text
    norm=lambda s:s.replace(r'\_', '_').replace('{,}','\ue000')
    color='#242c44'
    records=[]
    coverage=collections.Counter()
    def verify(markup):
        plain=re.sub(r'\\[firpq](?=\{)','',markup)
        for c in plain:
            if c in '{}^_\\' or c.isspace():continue
            if not fonts.has('SampleHand',c):coverage[c]+=1
    def formula(t):
        m=latex_to_markup(norm(t))
        verify(m)
        return m
    def equation(t):
        nb.eq(formula(t),indent=17,color=color)
        records.append(t)
    def aligned(t):
        t=re.sub(r'\\begin\{aligned\}|\\end\{aligned\}','',norm(t)).strip()
        rows=re.split(r'\\\\(?:\[[\d.]+pt\])?',t)
        parts=[tuple(x.strip() for x in row.split('&',1)) if '&' in row else (row.strip(),'') for row in rows if row.strip()]
        def build(sz):
            return [(Row(parse(nb.hand,formula(a),sz,color)), Row(parse(nb.hand,formula(b),sz,color))) for a,b in parts]
        size=nb.size
        pairs=build(size)
        lim=nb.W-2*nb.M-18
        wleft=max(a.w for a,b in pairs); wright=max(b.w for a,b in pairs)
        if wleft+wright>lim:
            size*=max(.72,min(1,lim/(wleft+wright)*.96))
            pairs=build(size);wleft=max(a.w for a,b in pairs)
        nb._ensure(sum(max(a.asc,b.asc)+max(a.desc,b.desc)+nb.G*.48 for a,b in pairs)+nb.G*.25)
        for (a,b),(aa,bb) in zip(pairs,parts):
            indent=max(5,wleft-a.w)
            nb._line(Row([a,b],size*.095),nb.M+14+indent,before=1.8)
            records.append(aa+bb)
    plan=recipe['lines']
    def flow(idx,kind):
        size=nb.size * (1.17 if kind=='title' else 1.06 if kind=='heading' else 1.0)
        row=[];remaining=nb.W-2*nb.M;avail=remaining; pending_gap=0
        before=nb.G*.22 if kind in ('title','heading') else 0
        if kind=='heading':nb._ensure(nb.G*2.7)
        def finish(items):
            nonlocal before
            if items:
                nb._line(Row(items),nb.M,before=before)
                before=0
        for tok in plan[str(idx)]:
            k=tok['type']
            if k=='break':
                pending_gap=max(pending_gap,size*.33);continue
            if k=='space':
                pending_gap=max(pending_gap,size*.33)
                continue
            tx=tok['text']
            if k=='prose':
                if 'metrics' in tok:
                    item=metrics_item(tok['metrics'],size,avail)
                    if tok.get('append'):
                        tail=Row(parse(nb.hand,inline(norm(tok['append'])),size,color))
                        item=Row([item,lettergap(max(size*.25,1)),tail])
                else:
                    item=Row(parse(nb.hand,inline(norm(tx)),size,color))
            elif k=='literal':
                if not tx.strip():
                    pending_gap=max(pending_gap,size*.37);continue
                if tx[0].isspace():pending_gap=max(pending_gap,size*.31)
                item=Row(parse(nb.hand,inline(norm(tx.strip())),size,color))
            else:
                item=Row(parse(nb.hand,inline(norm(tx)),size,color))
            if k=='prose':
                item.parts=prose.compose(tx,tok['id'],size,item.w,item.asc,item.desc,color)[0]
            if row and item.w+pending_gap>remaining:
                finish(row);row=[];remaining=avail;pending_gap=0
            if pending_gap and row:
                row.append(lettergap(pending_gap));remaining-=pending_gap
            row.append(item);remaining-=item.w;pending_gap=0
            if k=='literal' and tx[-1:].isspace():pending_gap=size*.31
        finish(row)
    prev=None
    for i,raw in enumerate(source.splitlines()):
        l=raw.strip()
        if not l: continue
        if l.startswith(r'\[') and l.endswith(r'\]'):
            expr=l[2:-2].strip()
            if r'\begin{aligned}' in expr:aligned(expr)
            else:equation(expr)
            prev='formula'
        elif l.startswith('## '):
            if i in recipe.get('keep_headings',[]):nb._ensure(nb.size*8.6)
            if prev: nb.space(.57)
            flow(i,'heading')
            prev='heading'
        elif l.startswith('# '):
            flow(i,'title'); nb.space(.27);prev='heading'
        else:
            flow(i,'body')
            prev='body'
    if 'equation_rows' in recipe and len(records)!=recipe['equation_rows']:
        raise ValueError('Unexpected equation row count')
    if 'pages' in recipe and len(nb.pages)!=recipe['pages']:
        raise ValueError('Unexpected page count')
    nb.save(str(output))
    return {'pages':len(nb.pages),'equation_rows':len(records),'duplicate_outlines':sum(prose.duplicates.values())}


def span_metrics(x):
    """Normalize earlier pen trajectories into only the five layout scalars."""
    import numpy as np
    strokes=[np.array(s,dtype=float) for s in x['strokes']]
    ref=max(.14,x['xh'])
    spans=sorted((float(s[:,0].min()),float(s[:,0].max())) for s in strokes)
    runs=[]
    for a,b in spans:
        if runs and a<=runs[-1][1]+.065*ref:runs[-1]=(runs[-1][0],max(runs[-1][1],b))
        else:runs.append((a,b))
    gaps=[((end+start)/2,start-end-.93*ref) for (_,end),(start,_) in zip(runs,runs[1:]) if start-end>1.17*ref]
    for st in strokes:
        for pivot,delta in reversed(gaps):
            if st[:,0].min()>pivot:st[:,0]-=delta
    pts=np.concatenate(strokes)
    x0,y0=map(float,pts.min(0));x1,y1=map(float,pts.max(0))
    if len(x['text'])<6:ref=max(ref,(y1-y0)*.44)
    return [x1-x0,y0,y1,float(x['baseline']),float(ref)]

def compare_pdfs(reference,candidate):
    """Compare rendered pages, not PDF metadata or compressed byte streams."""
    import fitz
    with fitz.open(reference) as a, fitz.open(candidate) as b:
        vector=[]; pixels=[]
        for x,y in zip(a,b):
            vector.append(x.rect==y.rect and x.get_drawings()==y.get_drawings())
            pixels.append(x.rect==y.rect and x.get_pixmap().samples==y.get_pixmap().samples)
        return {'reference_pages':len(a),'candidate_pages':len(b),
                'matching_vector_pages':sum(vector),'matching_pixel_pages':sum(pixels),
                'identical':len(a)==len(b) and all(vector) and all(pixels)}
