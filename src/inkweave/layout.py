"""Keep prose and math layout independent; no homework-specific inputs."""
from __future__ import annotations
import re
from pathlib import Path
from penpad import Notebook, fonts, register_font
from penpad.layout import Item, Row, parse
from penpad.latex import latex_to_markup
from penpad.document import inline
from . import prose

INK='#242c44'
CYR=re.compile(r'[А-Яа-яЁё]')
INLINE=re.compile(r'(?<!\\)\$(.+?)(?<!\\)\$')
TOKEN=re.compile(r'\S+|\s+')

def bundled_font():
    return Path(fonts.FONT_DIR)/'BadScript-Regular.ttf'

def math_item(nb,latex,size):
    return Row(parse(nb.hand,latex_to_markup(latex),size,INK))

def word_item(nb,text,size,ident):
    # Unsupported characters use Penpad's normal font fallback for that word.
    if not CYR.search(text) or not all(ord(c) in prose.cmap for c in text):
        return Row(parse(nb.hand,inline(text),size,INK))
    itm=Item()
    itm.parts,itm.w,itm.asc,itm.desc=prose.compose(text,ident,size,nb.W-2*nb.M,size*1.35,size*.50,INK)
    return itm

def aligned(nb,text):
    body=re.fullmatch(r'\\begin\{aligned\}\s*(.*?)\s*\\end\{aligned\}',text,flags=re.S)
    if body is None:
        nb.eq(latex_to_markup(text),indent=12,color=INK)
        return
    pairs=[]
    for row in re.split(r'\\\\(?:\[[^]]+\])?',body[1]):
        if not row.strip():continue
        left,_,right=row.partition('&')
        pairs.append(tuple(v.strip() for v in (left,right.replace('&',' '))))
    if not pairs:return
    def build(sz):
        return [(math_item(nb,a,sz),math_item(nb,b,sz)) for a,b in pairs]
    size=nb.size
    rows=build(size)
    w1=max(l.w for l,r in rows);w2=max(r.w for l,r in rows)
    maxw=nb.W-2*nb.M-22
    if w1+w2>maxw:
        size*=max(.15,.98*maxw/(w1+w2))
        rows=build(size);w1=max(l.w for l,r in rows)
    for l,r in rows:
        nb._line(Row([l,r],size*.095),nb.M+7+w1-l.w,before=1.8)

def prose_line(nb,line,number,seed,scale):
    size=nb.size*scale
    tokens=[]; cursor=[0]
    def fragment(s):
        for m in TOKEN.finditer(s):
            t=m[0]
            if t.isspace():
                tokens.append(None)
            else:
                tokens.append(word_item(nb,t,size,f'{seed}:{number}:{cursor[0]}'))
                cursor[0]+=1
    end=0
    for m in INLINE.finditer(line):
        fragment(line[end:m.start()])
        tokens.append(math_item(nb,m[1],size));end=m.end()
    fragment(line[end:])
    buf=[];width=0;gap=False
    def finish():
        if buf:nb._line(Row(buf),nb.M,before=nb.G*.085)
    for tok in tokens:
        if tok is None:
            gap=True;continue
        extra=size*.32 if gap and buf else 0
        if buf and width+extra+tok.w>nb.W-2*nb.M:
            finish();buf=[];width=0;extra=0
        if extra:
            blank=Item();blank.w=extra;buf.append(blank)
        buf.append(tok);width+=tok.w+extra;gap=False
    finish()

def render(text,output,*,font=None,context=None,style='B',seed=617,math_font=None,stats=None):
    if style not in 'ABC' or len(style)!=1:raise ValueError('Style must be A, B, or C')
    font=Path(font or bundled_font()).resolve()
    prose.load(font,context,style)
    if math_font:
        register_font('InkweaveMath',str(Path(math_font).resolve()))
    nb=Notebook(paper='a4-grid',style='casual',seed=seed,
                **({'font':'InkweaveMath','greek_font':'InkweaveMath'} if math_font else {}))
    nb.size*=.83
    text=re.sub(r'\\\[(.*?)\\\]',lambda m:'\n$$ '+m[1].strip()+' $$\n',text,flags=re.S)
    pending=None
    for i,raw in enumerate(text.splitlines(),1):
        line=raw.strip()
        if pending is not None:
            if line.endswith('$$'):
                pending.append(line[:-2].strip());aligned(nb,' '.join(pending));pending=None
            else:pending.append(line)
            continue
        if line.startswith('$$'):
            if len(line)>3 and line.endswith('$$'):aligned(nb,line[2:-2].strip())
            else:pending=[line[2:].strip()]
        elif line=='---':nb.page_break()
        elif not line:nb.space(.30)
        elif line.startswith('# '):prose_line(nb,line[2:],i,seed,1.18)
        elif line.startswith('## '):prose_line(nb,line[3:],i,seed,1.06)
        else:prose_line(nb,line,i,seed,1.0)
    if pending is not None:raise ValueError('Unclosed display math block')
    nb.save(str(output))
    if stats is not None:
        stats.update(pages=len(nb.pages), contextual_letters=sum(prose.native_usage.values()),
                     letters=sum(prose.counts.values()), joins=sum(prose.joins.values()),
                     exact_repeat_outlines=sum(prose.duplicates.values()))
    return nb
