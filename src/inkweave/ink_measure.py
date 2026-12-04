import numpy as np,fitz
from functools import lru_cache
from scipy.ndimage import distance_transform_edt
@lru_cache(maxsize=256)
def measure(key):
    pts=[p for _,seq in key for p in seq]
    x0=min(x for x,y in pts);y0=min(y for x,y in pts);y1=max(y for x,y in pts);x1=max(x for x,y in pts)
    z=.35
    px=lambda p:f'{(p[0]-x0)*z+4:.2f} {(y1-p[1])*z+4:.2f}'
    d=[]
    for typ,pts in key:
        if typ=='closePath':d.append('Z')
        else:d.append({'moveTo':'M','lineTo':'L','curveTo':'C'}[typ]+' '.join(map(px,pts)))
    svg=f'<svg xmlns="http://www.w3.org/2000/svg" width="{(x1-x0)*z+8:.2f}" height="{(y1-y0)*z+8:.2f}"><path fill="black" d="{" ".join(d)}"/></svg>'
    doc=fitz.open(stream=svg.encode(),filetype='svg')
    p=doc[0].get_pixmap(colorspace=fitz.csGRAY)
    g=np.frombuffer(p.samples,dtype=np.uint8).reshape((p.height,p.width))
    dt=distance_transform_edt(g<141)
    ridge=np.zeros_like(dt,dtype=bool)
    center=dt[1:-1,1:-1]
    for dy,dx in [(0,1),(1,0),(1,1),(-1,1)]:
        a=dt[1+dy:dt.shape[0]-1+dy,1+dx:dt.shape[1]-1+dx]
        b=dt[1-dy:dt.shape[0]-1-dy,1-dx:dt.shape[1]-1-dx]
        ridge[1:-1,1:-1] |= ((center>0) & (center>=a) & (center>=b) & ((center>a)|(center>b)))
    q=dt[ridge]
    if not len(q):return 10.,16.,24.
    return tuple((2*np.quantile(q,[.25,.5,.75])-1.05)/z)
def data(ops):
    return measure(tuple((typ,tuple(tuple(p) for p in seq)) for typ,seq in ops))
