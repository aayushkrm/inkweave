import json,tempfile,unittest
from pathlib import Path
import fitz
from fontTools.ttLib import TTFont
from inkweave.cli import main
from inkweave import prose
from inkweave.layout import bundled_font

class Tests(unittest.TestCase):
    def test_all_modes_and_reproducibility(self):
        with tempfile.TemporaryDirectory() as t:
            d=Path(t); src=d/'note.md'
            src.write_text('# Заметка\n\nТихий берег. Тихий берег. $s=vt$.\n\n'
                           '\\[\\begin{aligned} v &= \\frac{s}{t} \\\\ t &= \\frac{s}{v} \\end{aligned}\\]\n',
                           encoding='utf-8')
            for mode in 'ABC':
                out=d/f'{mode}.pdf'; stats=d/f'{mode}.json'
                main(['render',str(src),str(out),'--style',mode,'--stats',str(stats)])
                with fitz.open(out) as pdf:
                    self.assertGreater(len(pdf[0].get_drawings()),35)
                result=json.loads(stats.read_text())
                self.assertGreater(result['letters'],10)
                self.assertEqual(result['exact_repeat_outlines'],0)
                self.assertEqual(result['pages'],1)
            prose.load(bundled_font(),style='B')
            draw=lambda:prose.compose('Тихий','test',20,130,25,12)
            self.assertEqual(draw(),draw())
    def test_calibrate_and_build_font(self):
        with tempfile.TemporaryDirectory() as t:
            d=Path(t)
            raw=b'<svg xmlns="http://www.w3.org/2000/svg" width="100" height="100"><path d="M10 80 L13 64 L17 79 L10 80 Z"/><path d="M21 79 Q19 60 29 60 Q35 68 28 79 Z"/></svg>'
            svg=fitz.open(stream=raw,filetype='svg')
            pdf=d/'vectors.pdf'
            pdf.write_bytes(svg.convert_to_pdf())
            mapping=d/'mapping.json'
            main(['ink-map',str(pdf),str(mapping)])
            ids=[p['id'] for p in json.loads(mapping.read_text())[0]['paths']]
            self.assertEqual(len(ids),2)
            an=d/'label.json'; context=d/'context.json'; font=d/'letters.otf'
            an.write_text(json.dumps({'rows':[{'page':1,'baseline':80,'x_height':19,'words':[[{'char':'д','paths':ids[:1]},{'char':'а','paths':ids[1:],'joins_previous':True}]]}]}))
            main(['calibrate',str(pdf),str(an),str(context)])
            cfg=json.loads(context.read_text())
            self.assertEqual(cfg['joinable'],['да'])
            self.assertEqual(len(cfg['glyphs']),2)
            main(['build-font',str(context),str(font)])
            self.assertIn(ord('д'),TTFont(font).getBestCmap())
            src=d/'text.md'; src.write_text('да да да',encoding='utf-8')
            out=d/'custom.pdf'; stats=d/'stats.json'
            main(['render',str(src),str(out),'--font',str(font),'--context',str(context),'--stats',str(stats)])
            self.assertGreater(json.loads(stats.read_text())['contextual_letters'],0)
if __name__=='__main__':unittest.main()
