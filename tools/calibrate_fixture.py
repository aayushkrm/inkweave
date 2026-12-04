"""Measure individually labelled pen outlines and signed neighboring ink gaps."""
import fitz,json,statistics,collections,argparse
from pathlib import Path
parser=argparse.ArgumentParser(description='Rebuild connected glyph calibration for the bundled vector sheet')
parser.add_argument('sheet',type=Path)
parser.add_argument('output',type=Path)
args=parser.parse_args()
doc=fitz.open(args.sheet);p=doc[2]
ink={a['seqno']:a for a in p.get_drawings() if a['type']=='f' and a['fill']==(0,0,0)}
index=[]
for lo,hi in [(575,605),(620,654),(670,698),(708,733)]:
    bounds=fitz.Rect(32,lo,221,hi)
    chosen=sorted((d for d in ink.values() if bounds.contains(
        (d['rect'].x0+d['rect'].width/2,d['rect'].y0+d['rect'].height/2))),
        key=lambda d:d['rect'].x0)
    index.append([(d['seqno'],list(d['rect'])) for d in chosen])
# Consecutive groups here are optical annotations of single letters, never
# a glyph containing a full word. Breaks indicate distinct words.
labels=[
 [('Домашняя',[[0],[1],[2],[3],[4,5],[6,7,8],[9],[10]],{0:592,1:591.6,2:591.7,3:592,4:592,5:592,6:592,7:591.5}),
  ('работа',[[11],[12],[13],[14],[15,16],[17]],{i:589.2 for i in range(6)})],
 [('Формула',[[0,1],[2],[3],[4],[5],[6],[7]],{0:639.4,1:638,2:636.6,3:635.2,4:634.2,5:634,6:634}),
  ('Бернулли',[[8],[9],[10],[11,12],[13],[14],[15]],{0:640.5,1:640.5,2:640.4,3:639.3,4:639.1,5:639.2,6:638.7})],
 [('Случайная',[[0],[1],[2],[3],[4],[5,6],[7,8],[9],[10]],{0:685.5,1:685.3,2:685,3:684.8,4:684.5,5:684,6:683.7,7:683.2,8:683}),
  ('величина',[[11],[12],[13],[14],[15],[16],[17],[18]],{0:683.5,1:683,2:682.7,3:682.1,4:682.2,5:682,6:682,7:682.2})],
 [('Ровно',[[0,1],[2],[3],[4,5],[6]],{0:730.7,1:730,2:729.7,3:729.4,4:729.35}),
  ('мальчиков',[[9],[10],[11],[12],[13],[14],[15,16],[17],[18]],{0:728.4,1:728.8,2:729,3:728.4,4:728.6,5:727.6,6:728,7:727.9,8:727.9})]]
# The writer made the double л as one stroke. Learn gaps beside it, but
# don't package the double as an alternate of either individual character.
labels[1][1]=('Берну⌁и',labels[1][1][1],labels[1][1][2])
scales=[7.6,7.3,5.2,5.2]
db=collections.defaultdict(list);pairs=collections.defaultdict(list);pairrows=collections.defaultdict(list)
formatted=[]
for row,words in enumerate(labels):
 for word,groups,bases in words:
  assert len(word)==len(groups),(word,groups)
  last=None
  for i,(ch,g) in enumerate(zip(word,groups)):
   rec=[ink[index[row][j][0]] for j in g]
   bounds=fitz.Rect(rec[0]['rect'])
   for a in rec[1:]:bounds|=a['rect']
   k=480/scales[row]; base=bases[i]
   if last is not None and '⌁' not in last[1]+ch:
    signed=(bounds.x0-last[0].x1)*k
    pairs[last[1].lower()+ch.lower()].append(round(signed,1));pairrows[last[1].lower()+ch.lower()].append([row,round(signed,1)])
   last=(bounds,ch)
   if ch=='⌁':continue
   def xy(pt):return (round((pt.x-bounds.x0)*k,2),round((base-pt.y)*k,2))
   ops=[]
   for a in rec:
    before=None
    for typ,*pts in a['items']:
     if before is None or abs(before-pts[0])>.01:
      if before is not None:ops.append(('closePath',[]))
      ops.append(('moveTo',[xy(pts[0])]))
     if typ=='l':ops.append(('lineTo',[xy(pts[1])]))
     elif typ=='c':ops.append(('curveTo',[xy(p) for p in pts[1:]]))
     else:raise ValueError(typ)
     before=pts[-1]
    if before is not None:ops.append(('closePath',[]))
   db[ch].append(dict(ops=ops,box=[0,round((base-bounds.y1)*k,2),round(bounds.width*k,2),round((base-bounds.y0)*k,2)],prev=word[i-1].lower() if i else '',next=word[i+1].lower() if i+1<len(word) else '',row=row))
joinable='до ом ма аш шн аб бо от та рм му ул ла бе ну лу уч ай йн ве ел ич ов ал ль ьч'.split()
args.output.write_text(json.dumps({'version':1,'glyphs':db,'pairrows':pairrows,'joinable':joinable},ensure_ascii=False),encoding='utf-8')
print('Single-letter contextual samples:',sum(map(len,db.values())), 'characters:',len(db),'measured pair types:',len(pairs))
