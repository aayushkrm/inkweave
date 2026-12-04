import argparse,json
from pathlib import Path
from . import __version__
from .layout import render
from .calibrate import calibrate, ink_map
from .make_font import write_font
from .replay import replay, compare_pdfs, span_metrics

def main(argv=None):
    cli=argparse.ArgumentParser(prog='inkweave',description='Local rendering of Russian prose and LaTeX into handwritten-looking vector PDF')
    cli.add_argument('--version',action='version',version=__version__)
    sub=cli.add_subparsers(dest='command',required=True)
    r=sub.add_parser('render',help='render UTF-8 Markdown and LaTeX')
    r.add_argument('input',type=Path);r.add_argument('output',type=Path)
    r.add_argument('--font',type=Path,help='personal OpenType/TrueType glyph atlas')
    r.add_argument('--math-font',type=Path,help='optional separate math font')
    r.add_argument('--context',type=Path,help='optional measured context JSON')
    r.add_argument('--style',choices=('A','B','C'),default='B')
    r.add_argument('--seed',type=int,default=617)
    r.add_argument('--stats',type=Path)
    c=sub.add_parser('calibrate',help='measure individually labelled glyphs from a vector sheet')
    c.add_argument('sheet',type=Path);c.add_argument('annotations',type=Path);c.add_argument('output',type=Path)
    m=sub.add_parser('ink-map',help='list black vector path IDs for annotation')
    m.add_argument('sheet',type=Path);m.add_argument('output',type=Path)
    b=sub.add_parser('build-font',help='write a local font from an annotated glyph profile')
    b.add_argument('context',type=Path);b.add_argument('output',type=Path)
    x=sub.add_parser('replay',help='render a frozen layout bundle')
    x.add_argument('bundle',type=Path);x.add_argument('output',type=Path)
    x.add_argument('--stats',type=Path)
    v=sub.add_parser('compare',help='compare the vector drawings and page pixels of two PDFs')
    v.add_argument('reference',type=Path);v.add_argument('candidate',type=Path)
    sm=sub.add_parser('span-metrics',help='measure a JSON pen span for a replay manifest')
    sm.add_argument('span',type=Path);sm.add_argument('output',type=Path)
    a=cli.parse_args(argv)
    def read(path):return json.loads(path.read_text(encoding='utf-8'))
    def write(path,obj):path.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    try:
        if a.command=='render':
            stats={}
            context=read(a.context) if a.context else None
            if context is not None and context.get('version')!=1:
                raise ValueError('Expected a version 1 context file')
            render(a.input.read_text(encoding='utf-8'),a.output,font=a.font,context=context,style=a.style,
                   seed=a.seed,math_font=a.math_font,stats=stats)
            if a.stats:write(a.stats,stats)
        elif a.command=='calibrate':write(a.output,calibrate(a.sheet,read(a.annotations)))
        elif a.command=='build-font':write_font(read(a.context),a.output)
        elif a.command=='replay':
            result=replay(a.bundle,a.output)
            if a.stats:write(a.stats,result)
            else:print(json.dumps(result))
        elif a.command=='compare':
            result=compare_pdfs(a.reference,a.candidate)
            print(json.dumps(result))
            if not result['identical']:cli.exit(1)
        elif a.command=='span-metrics':write(a.output,span_metrics(read(a.span)))
        else:write(a.output,list(ink_map(a.sheet)))
    except (OSError,ValueError,TypeError,KeyError) as e:
        cli.exit(2,f'inkweave: {e}\n')

if __name__=='__main__':main()
