from pathlib import Path
import math,json,collections,pathops,argparse
from string import ascii_letters
from fontTools.pens.boundsPen import BoundsPen
from fontTools.ttLib import TTFont
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.t2CharStringPen import T2CharStringPen
from fontTools.pens.recordingPen import DecomposingRecordingPen, RecordingPen
from fontTools.pens.qu2cuPen import Qu2CuPen
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
parser=argparse.ArgumentParser(description='Build the alternate mathematical and handwriting outlines')
parser.add_argument('base_font',type=Path)
parser.add_argument('font',type=Path)
parser.add_argument('variants',type=Path)
cli=parser.parse_args()
orig=TTFont(cli.base_font)
chars=orig.getBestCmap().copy()
ogs=orig.getGlyphSet()
orig_metrics=orig['hmtx'].metrics
names=list(orig.getGlyphOrder());H={};records={}
for name in names:
    p=DecomposingRecordingPen(ogs);ogs[name].draw(p)
    records[name]=p.value
    H[name]=orig_metrics[name]
def strengthen(ops,extent):
    if not ops:return ops
    a=pathops.Path();pen=a.getPen()
    try:
        for op,args in ops:getattr(pen,op)(*args)
        b=pathops.Path(a)
        b.stroke(extent,pathops.LineCap.ROUND_CAP,pathops.LineJoin.ROUND_JOIN,4.0)
        b.convertConicsToQuads()
        c=pathops.Path();pathops.union([a,b],c.getPen());c.convertConicsToQuads()
        out=RecordingPen();c.draw(Qu2CuPen(out,max_err=.68,all_cubic=True))
        return out.value or ops
    except Exception:return ops
for name in list(records):
    records[name]=strengthen(records[name],14)

ru='абвгдеёжзийклмнопрстуфхцчшщъыьэюя'
aliases=dict(zip('аеорсухкАВЕКМНОРСТУХ','aeopcyxkABEKMHOPCTYX'))
assert len(aliases)==20
variants=collections.defaultdict(list)
def add(ch,ops,advance,kind):
    gn='uni%04X.alt%d'%(ord(ch),len(variants[ch])+1)
    names.append(gn);H[gn]=(round(advance),0);records[gn]=ops
    variants[ch].append((gn,kind))
for ch,a in aliases.items():
    sn=chars.get(ord(a))
    if sn:add(ch,records[sn],H[sn][0],'sheet')
# Alternate drawings use only individual contours measured from the letter sheet.
# Smooth, bounded outline morphs preserve stroke topology and character identity.
def name_for(ch):return chars[ord(ch)]
def transform(ops,f):return [(op,tuple(f(x,y) for x,y in args)) for op,args in ops]
# Draw variants by changing the constituent regions of each letter, not by
# moving an otherwise identical stamp. Profiles avoid large height changes.
profiles=[
# width, height, clockwise shear, upper/lower belly, x-bias wave, cross-height, tail curve
(.84,.98,.12,-.20,.045,.080,.045),
(1.14,.96,-.08,.24,-.05,-.055,-.035),
(.96,1.055,.16,.12,.064,.060,.065),
(1.08,1.01,-.14,-.27,-.054,-.070,-.068),
(.89,.96,-.15,.12,-.042,.044,.058),
(1.19,1.045,.060,.19,.037,-.047,-.045),
(1.02,.92,.19,-.13,-.062,.075,-.056),
(.95,1.04,-.055,.28,.05,-.093,.037),
(1.105,1.01,.082,-.17,.064,.052,.08),
]
rounds=set('аоеёсэзюврфьъАОСЭЮФРaocdeqbpQDO0 689'.replace(' ',''))
down=set('друфцщрзjyqpgf')
for ch in ru+ru.upper()+ascii_letters+'0123456789':
    gn=name_for(ch); a=H[gn][0]; ops=records[gn]
    b=BoundsPen(None)
    for op,args in ops:getattr(b,op)(*args)
    left,bottom,right,top=b.bounds
    body=max(70,top-max(0,bottom)); width=max(25,right-left); center=(left+right)*.5
    med=ch.islower(); digit=ch.isdigit()
    for v,(sx,sy,sl,belly,wave,knee,tail) in enumerate(profiles):
        phase=(ord(ch)%13)*.38+v*.49
        # Narrow upright strokes and digit landmarks should not be reshaped into other glyphs.
        limit=.66 if digit or ch in 'nlI1йЙi' else 1.0
        amp=1 if ch in rounds else .72
        wx=1+(sx-1)*limit
        def morph(x,y):
            u=(x-center)/width
            h=y/body
            hg=max(-.66,min(1.16,h))
            window=max(0.0,math.sin(math.pi*max(0,min(1,hg))))
            # Opposite bowl sides move in opposite directions, changing curvature
            # while the loop and all counters remain connected.
            body_bulge=belly*amp*(hg-.49)*window
            dx=(wx+body_bulge-1)*u*width
            dx+=sl*limit*(y-.1*body)*.27
            dx+=wave*width*math.sin(3.2*hg+phase)*window
            # Curve changes concentrated at the ends of ascenders or tails.
            if ch in down and h<0:
                dx+=tail*body*math.sin(min(.58,-h)*math.pi)
            dy=(sy-1)*y+knee*body*window*(.61+.28*math.sin(3.8*u+phase))
            if ch in 'лЛмМ':
                # Change the arch's apex and the lower foot independently.
                dx+=(belly*.45+sl*.21)*width*max(0,hg)**1.35
                dy+=tail*.95*body*math.sin(2.5*u+phase)*max(0,hg)
            if ch in 'нНиИпПтТ':
                # Vary cross-stroke height and the two stem endings without tilting the whole glyph.
                dy+=knee*.73*body*window + tail*.52*body*math.sin(3*u)*max(0,hg)
            if ch in 'друфцщ' and h<0:
                dy+=tail*body*min(1,-2*h)
            if ch in 'еёаеёа':
                # The eye and exit stroke can open or tighten independently.
                dx+=belly*.24*width*math.exp(-((hg-.69)/.25)**2)
                dy+=knee*.42*body*math.exp(-((hg-.48)/.25)**2)
            return x+dx,y+dy
        add(ch,transform(ops,morph),a+(wx-1)*width,'geometry')
pdf_variants={}
n=0
for ch,values in variants.items():
    for gn,kind in values:
        cp=0xE100+n;n+=1
        chars[cp]=gn
        pdf_variants.setdefault(ch,[]).append(chr(cp))
# An installable OpenType font gets joins through contextual substitutions, not
# copied fragments of words. A sweep between anchor points is a separate contour.
def center_samples(ops):
    pts=[];prior=None
    for op,args in ops:
        if op=='moveTo':prior=args[0];pts.append(prior)
        elif op=='lineTo':
            a=args[0]
            for k in range(1,5):
                t=k/4;pts.append(tuple(prior[i]*(1-t)+a[i]*t for i in [0,1]))
            prior=a
        elif op=='curveTo':
            a,b,c=args
            for k in range(1,8):
                t=k/7; u=1-t;pts.append(tuple(prior[i]*u**3+3*a[i]*t*u*u+3*b[i]*t*t*u+c[i]*t**3 for i in [0,1]))
            prior=c
    return pts
def wing(a,b,w=9.6):
    p,q=a,b
    dx=q[0]-p[0];dy=q[1]-p[1]
    aa=(p[0]+.38*dx,p[1]-min(21,abs(dx)*.25))
    bb=(p[0]+.71*dx,q[1]+min(12,abs(dx)*.11))
    def f(t):
        u=1-t
        return tuple(p[i]*u**3+3*aa[i]*t*u*u+3*bb[i]*t*t*u+q[i]*t**3 for i in (0,1))
    top=[];bot=[]
    for t in range(13):
        x,y=f(t/12)
        top.append((x,y+w*(.72+.28*math.sin(math.pi*t/12))))
        bot.append((x,y-w*(.72+.28*math.sin(math.pi*t/12))))
    pts=top+bot[::-1]
    return [('moveTo',(pts[0],))]+[('lineTo',(pt,)) for pt in pts[1:]]+[('closePath',())]
allforms=[];initial=[];medial=[];final=[]
for ch in ru:
    base=name_for(ch)
    for var in [base]+[x[0] for x in variants[ch]]:
        allforms.append(var)
        width=H[var][0]
        ops=records[var]
        pts=center_samples(ops)
        lo=min(p[0] for p in pts);hi=max(p[0] for p in pts)
        y0=112
        hin=170 if ch in 'оасэдяеб' else 100
        hout=183 if ch in 'овъьюф' else 95
        pin=min(pts,key=lambda p:abs(p[0]-lo)*1.3+abs(p[1]-hin))
        pout=min(pts,key=lambda p:abs(p[0]-hi)*1.2+abs(p[1]-hout))
        a=wing((-3,y0),pin);b=wing(pout,(width+3,y0))
        for suff,extra,ls in [('init',b,initial),('medi',a+b,medial),('fina',a,final)]:
            k=var+'.'+suff
            H[k]=H[var];names.append(k);records[k]=ops+extra;ls.append(k)
G={}
for n in names:
    p=T2CharStringPen(H[n][0],None)
    for op,args in records[n]:getattr(p,op)(*args)
    G[n]=p.getCharString()
fb=FontBuilder(1000,isTTF=False)
fb.setupGlyphOrder(names);fb.setupCharacterMap(chars)
fb.setupCFF('AyushHandVariations-Regular',{'FullName':'Ayush Hand Variations Regular','FamilyName':'Ayush Hand Variations','Weight':'Regular'},G,{})
fb.setupHorizontalMetrics(H);fb.setupHorizontalHeader(ascent=900,descent=-258)
fb.setupNameTable({'familyName':'Ayush Hand Variations','styleName':'Regular','uniqueFontIdentifier':'AyushHandVariations-Regular-1.0','fullName':'Ayush Hand Variations Regular','psName':'AyushHandVariations-Regular','version':'Version 1.0'})
fb.setupOS2(sTypoAscender=900,sTypoDescender=-258,usWinAscent=965,usWinDescent=295,sxHeight=492,sCapHeight=660);fb.setupPost()
def clas(n,ls):return '@'+n+' = ['+' '.join(ls)+'];\n'
features='languagesystem DFLT dflt;\nlanguagesystem cyrl dflt;\nlanguagesystem latn dflt;\n'
features+=clas('Plain',allforms)+clas('Initial',initial)+clas('Medial',medial)+clas('Final',final)+clas('Lower',allforms+initial+medial+final)
features+=clas('PrevA',[name_for(c) for c in 'аеикмнопрстуфхчшщыэюя'])
features+=clas('PrevB',[name_for(c) for c in 'бвгдёжзлцъь']+[name_for(c) for c in '0123456789'])
features+='feature calt {\nlookup chooseShapes {\n'
for ch,ls in variants.items():
    if ch not in ru and not ch.isdigit():continue
    g=name_for(ch)
    features+=f"sub @PrevA {g}' by {ls[0][0]};\n"
    if len(ls)>1:features+=f"sub @PrevB {g}' by {ls[1][0]};\n"
features+='} chooseShapes;\n'
features+="lookup middle {sub @Lower @Plain' @Lower by @Medial;} middle;\nlookup beginword {ignore sub @Lower @Plain' @Lower; sub @Plain' @Lower by @Initial;} beginword;\nlookup endword {ignore sub @Lower @Plain' @Lower; sub @Lower @Plain' by @Final;} endword;\n} calt;\n"
for idx in (0,1,2):
    fname='ss%02d'%(idx+1)
    features+=f'feature {fname} {{\n'
    for ch,ls in variants.items():
        if len(ls)>idx:features+=f'sub {name_for(ch)} by {ls[idx][0]};\n'
    features+=f'}} {fname};\n'
features+='feature rand {\n'
for ch,opts in variants.items():
    features+=f"sub {name_for(ch)} from ["+' '.join(g for g,k in opts)+'];\n'
features+='} rand;\n'
addOpenTypeFeaturesFromString(fb.font,features)
fb.save(cli.font)
cli.variants.write_text(json.dumps(pdf_variants,ensure_ascii=False))
print(f'Font glyphs: {len(names)}. Alternate outlines by origin:',collections.Counter(kind for ls in variants.values() for _,kind in ls))
print('Alternate coverage:', ''.join(pdf_variants))
