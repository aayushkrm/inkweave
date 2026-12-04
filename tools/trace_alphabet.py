import fitz,statistics,math,json,argparse
from pathlib import Path
from string import ascii_uppercase,ascii_lowercase,digits
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.t2CharStringPen import T2CharStringPen
parser=argparse.ArgumentParser(description='Trace the three-page vector grid into the measured base OTF')
parser.add_argument('sheet',type=Path)
parser.add_argument('output',type=Path)
parser.add_argument('--metrics',type=Path)
cli=parser.parse_args()
sheet=cli.sheet
doc=fitz.open(sheet)
ru='АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ'
maps=[ru+ru.lower(),ascii_uppercase+ascii_lowercase+digits,
'αβγδεθλμπρστφΦωΣΠΩΓΔΘΛ+−-=×÷/()[]{}.,:;!?≈≤≥≠√∑∫→⇒%^_|∞∂∇·—№«»']
db={}
for p,cmap in zip(doc,maps):
    draws=p.get_drawings()
    grid=[x['rect'] for x in draws if len(x['items'])==1 and x['items'][0][0]=='re' and x['color'] and abs(x['color'][0]-.62)<.02]
    ink=[x for x in draws if x['type']=='f' and x['fill']==(0,0,0)]
    for ch,c in zip(cmap,grid):
        g=[x for x in ink if fitz.Point((x['rect'].x0+x['rect'].x1)/2,(x['rect'].y0+x['rect'].y1)/2) in c]
        assert g,ch
        db[ch]=g
for c,src in {'<':'≤','>':'≥'}.items():db[c]=[min(db[src],key=lambda x:x['rect'].y0)]
for c,src in {'–':'—','ϕ':'φ','\ue000':',','∏':'Π'}.items():db[c]=db[src]
chars={ord(c):'uni%04X'%ord(c) for c in db}; chars[32]='space'
G={'.notdef':T2CharStringPen(500,None).getCharString(),'space':T2CharStringPen(365,None).getCharString()}
H={'.notdef':(500,0),'space':(365,0)}
# Group physical measurements from the letter sheet; do not make every outline the same height.
tail={'g':.28,'j':.23,'p':.29,'q':.31,'y':.24,'д':.30,'р':.29,'у':.27,'ф':.18,'ц':.15,'щ':.18,'γ':.20,'ρ':.29,'μ':.16,'φ':.22,'Д':.11,'Ц':.13,'Щ':.13}
tall=set('bdfhkltб') 
def bounds(g):
    b=fitz.Rect(g[0]['rect'])
    for item in g[1:]:b|=item['rect']
    return b
def group(c):
    if c.isdigit():return 'digit'
    if c.isupper():return 'capital'
    if c in tall:return 'ascender'
    if c.islower():return 'body'
    return 'operator'
# Do not let dots, marks, or unusually long tails influence the body reference.
basis={k:statistics.median(bounds(g).height*(1-tail.get(c,0)) for c,g in db.items() if group(c)==k and c not in 'ёЁйЙij') for k in ('digit','capital','ascender','body')}
metric={}

special={
 '.':(60,0),',':(185,-90),'\ue000':(185,-90),'·':(57,250),':':(366,10),';':(435,-75),'!':(650,0),'?':(650,0),
 '-':(23,255),'−':(25,252),'—':(20,250),'–':(20,250),'_':(18,-105),
 '+':(402,55),'=':(260,127),'≈':(285,115),'≠':(460,25),'<':(390,58),'>':(390,58),'≤':(500,15),'≥':(500,15),
 '×':(400,55),'÷':(440,33),'(': (735,-110),')':(735,-110),'[':(730,-115),']':(730,-115),'{':(750,-110),'}':(750,-110),
 'φ':(642,-122),'ϕ':(642,-122),'Φ':(662,0),'λ':(600,0),'∑':(720,-120),'∏':(690,-115),'√':(720,-100),'∫':(790,-160),
 '№':(610,0),'«':(375,55),'»':(375,55),'∞':(300,100),'→':(285,108),'⇒':(382,55),'%':(672,0),'/':(635,-48),'^':(305,282)
}
wfix={'-':402,'−':418,'—':735,'–':490,'_':480,'·':68,'.':67,',':112,'\ue000':112,':':83,';':129,'|':33,
          '=':470,'≤':436,'≥':436,'<':373,'>':373,'≈':498,'+':420,'×':392}
for c,g in db.items():
    b=bounds(g)
    kind=group(c);t=tail.get(c,0)
    nominal={'digit':665,'capital':684,'ascender':637,'body':490,'operator':450}[kind]
    if kind=='operator':
        target=nominal;base=0
    else:
        body=b.height*(1-t)
        rel=min(1.20,max(.80,body/basis[kind]))
        # Keep the sheet's individual proportions, with softer limits for spacing.
        xh=nominal*rel**.43
        target=xh/(1-t);base=-target*t
        if c in 'оосOСОoс':
            base-=11;target+=18
        if c in 'ёЁйЙ':
            target*=1.13
        if c in 'ij':
            target*=1.10
    target,base=special.get(c,(target,base)); hs=target/max(.15,b.height)
    raw_w=b.width*hs
    high=1075 if c in 'ШЩшщЖжЫыЮюMW№∑' else (1000 if c.isupper() else 925)
    w=raw_w if raw_w<high else high+.32*(raw_w-high)
    w=wfix.get(c,w)
    if c=='1':w=min(w,310)
    ws=w/max(.1,b.width)
    # Optical bearings differ for inward strokes, bowls, and tall upright stems.
    lsb=42 if c.isalpha() else 36
    rsb=57 if c.isalpha() else 49
    if c in 'осОСооееasoc':lsb-=5;rsb-=7
    if c in 'лЛдДмМ':lsb-=9;rsb+=2
    if c in 'ijlI1|':lsb+=9;rsb+=10
    metric[c]={'native_aspect':round(b.width/b.height,3),'outline_aspect':round(w/target,3),'baseline':round(base,2),'body_group':kind}
    key=chars[ord(c)];adv=round(lsb+w+rsb)
    pen=T2CharStringPen(adv,None)
    def xy(p):return (lsb+(p.x-b.x0)*ws,base+(b.y1-p.y)*hs)
    for path in g:
        prev=None
        for typ,*pts in path['items']:
            if prev is None or abs(prev-pts[0])>.01:
                if prev is not None:pen.closePath()
                pen.moveTo(xy(pts[0]))
            if typ=='l':pen.lineTo(xy(pts[1]))
            elif typ=='c':pen.curveTo(*(xy(p) for p in pts[1:]))
            else:raise ValueError(typ)
            prev=pts[-1]
        if prev is not None:pen.closePath()
    G[key]=pen.getCharString(); H[key]=(adv,lsb)
fb=FontBuilder(1000,isTTF=False)
fb.setupGlyphOrder(list(G));fb.setupCharacterMap(chars)
fb.setupCFF('SampleHand-Regular',{'FullName':'Sample Hand Regular','FamilyName':'Sample Hand','Weight':'Regular'},G,{})
fb.setupHorizontalMetrics(H);fb.setupHorizontalHeader(ascent=885,descent=-245)
fb.setupNameTable({'familyName':'Sample Hand','styleName':'Regular','uniqueFontIdentifier':'SampleHand-Regular','fullName':'Sample Hand Regular','psName':'SampleHand-Regular'})
fb.setupOS2(sTypoAscender=885,sTypoDescender=-245,usWinAscent=940,usWinDescent=275,sxHeight=492,sCapHeight=660);fb.setupPost()
fb.save(cli.output)

if cli.metrics:
    cli.metrics.write_text(json.dumps({'body_medians':basis,'glyphs':metric},ensure_ascii=False))
