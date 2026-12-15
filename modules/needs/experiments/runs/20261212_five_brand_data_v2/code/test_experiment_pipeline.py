"""Meaningful synthetic tests for metrics, grouping and fixed-rule behavior."""
import copy
import unittest
from integrate_experiment_data import build_groups, near_pairs, allocate_groups
from evaluate_rules import metrics
from needs_rule_baseline import predict


class ExperimentTests(unittest.TestCase):
    def test_hand_calculated_confusion_and_macro(self):
        m=metrics(['0','0','0','1','1','1','1'],['0','0','1','0','1','1','1'])
        self.assertEqual(m['confusion_matrix']['matrix'],[[2,1],[1,3]])
        self.assertAlmostEqual(m['precision'],.75);self.assertAlmostEqual(m['recall'],.75)
        self.assertAlmostEqual(m['macro_f1'],(.75+2/3)/2)
    def test_all_negative_predictions(self):
        m=metrics(['0','1'],['0','0']);self.assertEqual(m['f1'],0);self.assertAlmostEqual(m['macro_f1'],1/3)
    def test_invalid_or_empty_labels_fail(self):
        for a,b in [([],[]),(['uncertain'],['0']),(['1'],[])]:
            with self.assertRaises(ValueError):metrics(a,b)
    def test_full_corpus_duplicate_links_threads(self):
        docs=[{'doc_id':'A','note_id':'N1','text_clean':'这是一个完全相同的长句子示例。'},{'doc_id':'B','note_id':'N2','text_clean':'这是一个完全相同的长句子示例。'},{'doc_id':'C','note_id':'N2','text_clean':'另一个短语'}]
        groups=build_groups(docs);self.assertEqual(len(set(groups.values())),1)
    def test_exact_short_and_near_long_detected(self):
        rows=[{'sentence_text':'太甜啦！'},{'sentence_text':'太甜啦'},{'sentence_text':'我希望以后每一家门店都能提供更小规格的杯子方便携带。'},{'sentence_text':'我希望以后每一家门店都能提供更小规格的杯子方便携带啊。'}]
        p=near_pairs(rows);self.assertTrue(any(i==0 and j==1 for i,j,_,_ in p));self.assertTrue(any(i==2 and j==3 for i,j,_,_ in p))
    def test_group_split_deterministic_and_no_shared_group(self):
        rows=[{'experiment_group_id':f'G{i//2}','brand_primary':'甲品牌','has_need_gold':str(i%2)} for i in range(40)]
        a=copy.deepcopy(rows);b=copy.deepcopy(rows);allocate_groups(a);allocate_groups(b);self.assertEqual(a,b)
        self.assertTrue({r['experiment_group_id'] for r in a if r['split']=='train'}.isdisjoint(r['experiment_group_id'] for r in a if r['split']=='dev'))
        self.assertTrue(any(r['split']=='dev' for r in a))
    def test_negation_local_not_whole_sentence(self):
        self.assertEqual(predict('这杯不难喝。')['prediction'],'0')
        self.assertEqual(predict('这杯不难喝，但服务态度很差。')['prediction'],'1')
    def test_pain_not_only_explicit_hope(self):
        self.assertEqual(predict('饮料太甜，奶精味重。')['prediction'],'1')
        self.assertEqual(predict('今天买到的茶饮真好喝。')['prediction'],'0')
    def test_workforce_context(self):
        self.assertEqual(predict('希望明天排班能早些出来。')['prediction'],'0')
        self.assertEqual(predict('顾客投诉太甜，希望门店改进排班。')['prediction'],'1')


if __name__=='__main__':unittest.main(verbosity=2)
