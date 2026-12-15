"""Synthetic workflow tests only: never use reserved test text to tune logic."""
import copy
import json
import subprocess
import sys
import shutil
import uuid
from contextlib import contextmanager
import unittest
from datetime import date
from pathlib import Path
from openpyxl import load_workbook
from prepare_annotation import SOURCE_FIELDS, LABEL_FIELDS, packet, sentence_spans, sha, write_csv
from collect_annotations import validate, compare, resolve, table, adjudication_packet, checked_master

TODAY=date.today().isoformat()


@contextmanager
def local_temp():
    # Windows Python 3.14 mode-0700 tempfile directories are inaccessible to this
    # restricted token. Use a regular workspace directory and verify cleanup scope.
    parent=(Path(__file__).resolve().parents[3]/'audit').resolve()
    target=parent/('synthetic_annotation_test_'+uuid.uuid4().hex)
    target.mkdir()
    try:yield str(target)
    finally:
        assert target.resolve().parent==parent and target.name.startswith('synthetic_annotation_test_')
        shutil.rmtree(target)



def source(i):
    text=f'这是人工构造的流程测试句子编号{i}。'
    return dict(zip(SOURCE_FIELDS,[f'S{i}',f'D{i}',f'N{i}',f'G{i}','喜茶',text,'0',str(len(text))]))


def annotated(i,label,name):
    return dict(source(i),has_need_gold=label,need_type_gold='痛点' if label=='1' else '',uncertainty_reason='需要上下文' if label=='uncertain' else '',annotator=name,review_date=TODAY,notes='')


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.master={f'S{i}':source(i) for i in range(3)}
        self.a={f'S{i}':annotated(i,y,'审核甲') for i,y in enumerate(['0','1','uncertain'])}
        self.b={f'S{i}':annotated(i,y,'审核乙') for i,y in enumerate(['0','0','1'])}

    def test_literal_offsets(self):
        text='  糖度3.5，不太甜。\n希望有小杯！ “真好喝？” '
        spans=list(sentence_spans(text))
        self.assertEqual(len(spans),3)
        self.assertIn('3.5，不太甜',spans[0][2])
        for lo,hi,s in spans:self.assertEqual(text[lo:hi],s)

    def test_blank_labels_blocked(self):
        rows=[dict(r,has_need_gold='') for r in self.a.values()]
        with self.assertRaises(ValueError):validate(rows,self.master)

    def test_changed_source_blocked(self):
        rows=copy.deepcopy(list(self.a.values()));rows[0]['sentence_text']='偷偷换句'
        with self.assertRaises(ValueError):validate(rows,self.master)

    def test_duplicate_missing_extra_ids_blocked(self):
        for rows in [list(self.a.values())[:2],[*self.a.values(),self.a['S0']],[*self.a.values(),annotated(8,'0','审核甲')]]:
            with self.subTest(size=len(rows)),self.assertRaises(ValueError):validate(rows,self.master)

    def test_uncertain_reason_and_provenance_required(self):
        for key,new in [('uncertainty_reason',''),('annotator',''),('review_date',''),('review_date','2099-12-31')]:
            rows=copy.deepcopy(list(self.a.values()));rows[2][key]=new
            with self.subTest(key=key),self.assertRaises(ValueError):validate(rows,self.master)

    def test_type_schema_matches_manual(self):
        rows=copy.deepcopy(list(self.a.values()));rows[1]['need_type_gold']='未满足'
        self.assertEqual(len(validate(rows,self.master)),3)
        rows[0]['need_type_gold']='痛点'
        with self.assertRaises(ValueError):validate(rows,self.master)

    def test_reordering_and_disagreements(self):
        a=validate(list(reversed(list(self.a.values()))),self.master)
        agree,pending,stats=compare(a,self.b,self.master)
        self.assertEqual([r['sentence_id'] for r in agree],['S0'])
        self.assertEqual({r['sentence_id'] for r in pending},{'S1','S2'})
        self.assertEqual(stats['both_decisive_count'],2)
        self.assertEqual(stats['binary_agreement_on_both_decisive'],.5)
        self.assertEqual(stats['cohen_kappa_on_both_decisive'],0)

    def test_same_person_blocked(self):
        for r in self.b.values():r['annotator']='审核甲'
        with self.assertRaises(ValueError):compare(self.a,self.b,self.master)

    def test_adjudication_never_auto_fills(self):
        agreed,pending,_=compare(self.a,self.b,self.master)
        with self.assertRaises(ValueError):resolve(agreed,pending,pending)
        judged=[dict(r,final_label='uncertain' if r['sentence_id']=='S2' else '1',final_type='',adjudicator='仲裁丙',adjudication_date=TODAY,adjudication_reason='按统一口径审定') for r in pending]
        resolved=resolve(agreed,pending,judged)
        self.assertEqual(sum(r['final_label']=='uncertain' for r in resolved),1)
        bad=copy.deepcopy(judged);bad[0]['label_A']='0'
        with self.assertRaises(ValueError):resolve(agreed,pending,bad)
        bad=copy.deepcopy(judged);bad[0]['adjudicator']='审核甲'
        with self.assertRaises(ValueError):resolve(agreed,pending,bad)

    def test_workbook_formulas_blocked(self):
        with local_temp() as tmp:
            p=Path(tmp)/'a.xlsx';packet(p,list(self.a.values()),'synthetic',[])
            w=load_workbook(p);w['标注']['N2']='=1+1';w.save(p)
            with self.assertRaises(ValueError):table(p)

    def test_cli_full_synthetic_roundtrip_and_hash_guard(self):
        script=Path(__file__).with_name('collect_annotations.py')
        with local_temp() as tmp:
            root=Path(tmp);pack=root/'packet';mg=pack/'management';mg.mkdir(parents=True)
            write_csv(mg/'test_master.csv',SOURCE_FIELDS,list(self.master.values()))
            write_csv(mg/'train_dev_master.csv',SOURCE_FIELDS,list(self.master.values()))
            write_csv(mg/'group_reservations.csv',['group_id','reservation'],[{'group_id':'G0','reservation':'blind_test'}])
            hashes={f'management/{f.name}':sha(f) for f in mg.iterdir()}
            (mg/'manifest.json').write_text(json.dumps({'artifact_sha256':hashes}),encoding='utf-8')
            for name,rows in [('A',list(self.a.values())),('B',list(reversed(list(self.b.values()))))]:packet(root/f'{name}.xlsx',rows,'synthetic',[])
            def cli(*args):
                r=subprocess.run([sys.executable,'-X','utf8',str(script),'--packet',str(pack),*map(str,args)],capture_output=True,text=True,encoding='utf-8')
                self.assertEqual(r.returncode,0,r.stderr)
            review=root/'review'
            cli('compare','--a',root/'A.xlsx','--b',root/'B.xlsx','--out',review)
            self.assertFalse((review/'test_gold.csv').exists())
            w=load_workbook(review/'分歧仲裁.xlsx');s=w['仲裁'];keys={c.value:c.column for c in s[1]}
            for i in range(2,s.max_row+1):
                for k,v in dict(final_label='uncertain' if i==3 else '1',adjudicator='仲裁丙',adjudication_date=TODAY,adjudication_reason='合成样本检查').items():s.cell(i,keys[k],v)
            judged=root/'judged.xlsx';w.save(judged)
            cli('finalize','--review',review,'--adjudicated',judged,'--out',root/'frozen')
            report=json.loads((root/'frozen/freeze_report.json').read_text(encoding='utf-8'))
            self.assertEqual((report['gold_count'],report['excluded_uncertain']),(2,1))
            cli('supplement','--files',root/'A.xlsx','--out',root/'supplement')
            self.assertTrue((root/'supplement/train_dev_binary_labels.csv').exists())
            with (mg/'test_master.csv').open('a',encoding='utf-8') as f:f.write('\n')
            with self.assertRaises(ValueError):checked_master(pack,'test_master.csv')


if __name__=='__main__':unittest.main(verbosity=2)
