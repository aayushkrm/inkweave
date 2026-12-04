"""Write a local Unicode OTF from normalized glyph outlines."""
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.t2CharStringPen import T2CharStringPen

def write_font(context,target):
    cmap={}; adv={}; chars={}
    def add(name,width,ops):
        pen=T2CharStringPen(width,None)
        for k,pts in ops:getattr(pen,k)(*(tuple(p) for p in pts))
        chars[name]=pen.getCharString();adv[name]=(width,0)
    add('.notdef',450,[])
    add('space',350,[]);cmap[32]='space'
    for ch,values in context['glyphs'].items():
        if len(ch)!=1 or ch.isspace() or not values:continue
        # The source profile controls selection of the default (first observation).
        g=values[0]
        name=f'uni{ord(ch):04X}'
        add(name,max(80,round(g['box'][2]-g['box'][0]+75)),g['ops']);cmap[ord(ch)]=name
    if len(cmap)<2:raise ValueError('No printable glyphs')
    fb=FontBuilder(1000,isTTF=False)
    fb.setupGlyphOrder(list(chars));fb.setupCharacterMap(cmap)
    fb.setupCFF('InkweaveLocal',{'FullName':'Inkweave Local','FamilyName':'Inkweave Local','Weight':'Regular'},chars,{})
    fb.setupHorizontalMetrics(adv);fb.setupHorizontalHeader(ascent=930,descent=-320)
    fb.setupNameTable({'familyName':'Inkweave Local','styleName':'Regular','uniqueFontIdentifier':'Inkweave Local 1','fullName':'Inkweave Local','psName':'InkweaveLocal'})
    fb.setupOS2(sTypoAscender=930,sTypoDescender=-320,usWinAscent=1050,usWinDescent=420);fb.setupPost()
    fb.save(target)
