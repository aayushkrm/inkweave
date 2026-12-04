import os,tempfile,unittest,json
from pathlib import Path
from inkweave.replay import replay, compare_pdfs, span_metrics
from inkweave.cli import main

class ReplayTests(unittest.TestCase):
    def test_synthetic_replay(self):
        with tempfile.TemporaryDirectory() as t:
            d=Path(t)
            (d/'document.md').write_text('# Заметка\n\nТихий берег.\n\n\\[ x=1 \\]\n',encoding='utf-8')
            (d/'layout.json').write_text(json.dumps({'version':1,'pages':1,'equation_rows':1,'lines':{
                '0':[{'type':'prose','id':'title','text':'Заметка'}],
                '2':[{'type':'prose','id':'body','text':'Тихий берег.','metrics':[2,-.4,.15,0,.4]}]
            }}))
            a=d/'a.pdf';b=d/'b.pdf'
            main(['replay',str(d),str(a)])
            self.assertEqual(replay(d,b)['equation_rows'],1)
            self.assertTrue(compare_pdfs(a,b)['identical'])
    def test_span_metrics(self):
        v=span_metrics({'text':'word','baseline':0,'xh':.4,'strokes':[[[0,-.4],[.4,0]]]})
        self.assertEqual(v,[.4,-.4,0.,0.,.4])
    @unittest.skipUnless(os.environ.get('INKWEAVE_TEST_EXACT')=='1','opt in to the full 10-page regression')
    def test_original_fixture(self):
        bundle=Path(__file__).resolve().parents[1]/'reproduction'
        with tempfile.TemporaryDirectory() as t:
            b=Path(t)/'output.pdf'
            r=replay(bundle,b)
            self.assertEqual(r['equation_rows'],110)
            self.assertTrue(compare_pdfs(bundle/'reference.pdf',b)['identical'])
