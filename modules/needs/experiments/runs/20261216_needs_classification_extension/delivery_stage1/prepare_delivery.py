"""Snapshot original dependencies and create SHA-pinned relative resource catalog."""
import sys,subprocess,json,platform,importlib.metadata as md
from stage_common import *
def main():
 before=json.loads((EXPERIMENT/'protection_before.json').read_text(encoding='utf-8'))
 tracked=subprocess.run(['git','ls-files','-z'],cwd=ROOT,capture_output=True,check=True).stdout.decode('utf-8').split('\0')
 paths=set(before)|{r for r in tracked if r and (ROOT/r).is_file()}
 paths|={str(p.relative_to(ROOT)) for p in EXPERIMENT.rglob('*') if p.is_file() and not p.is_relative_to(STAGE) and 'runtime_cache' not in p.parts}
 dump(STAGE/'original_files_before.json',{r:sha(ROOT/r) for r in sorted(paths)})
 base='modules/needs/experiments/';runs=base+'runs/';new=runs+EXPERIMENT.name+'/'
 def entry(role,files,required,version):
  return {'role':role,'version':version,'required_in_default_pipeline':required,'files':[{'path':r,'sha256':sha(ROOT/r),'bytes':(ROOT/r).stat().st_size} for r in files]}
 def folder(rel):return [str(p.relative_to(ROOT)).replace('\\','/') for p in sorted((ROOT/rel).glob('*')) if p.is_file() and p.name!='.gitattributes']
 resources={
 'binary_tfidf':entry('需求有无主模型',[runs+'20261212_five_brand_baselines_v2/tfidf_lr/model.joblib'],True,'five_brand_baselines_v2/tfidf_lr/lr_02'),
 'rules':entry('分歧对照规则',[base+'needs_rule_baseline.py'],True,'frozen_rules_v1'),
 'type_tfidf_lr':entry('四类候选',[new+'models/type_tfidf_lr.joblib',new+'models/type_selection.json'],True,'extension_20261216/type_tfidf_lr'),
 'topic_index':entry('26类主题候选与原句证据',[new+'models/topic_references.csv',new+'models/topic_reference_embeddings.npy',new+'models/topic_tfidf_index.joblib',new+'models/formal26_labels.json',new+'models/topic_selection.json'],True,'extension_20261216/reference397'),
 'semantic_encoder':entry('固定MiniLM语义编码',folder(base+'pretrained/paraphrase-multilingual-MiniLM-L12-v2'),True,'paraphrase-multilingual-MiniLM-L12-v2/local_snapshot'),
 'bert_comparator':entry('可选二分类分歧对照',folder(runs+'20261212_five_brand_bert_v4/seed_42/best_checkpoint'),False,'bert_v4/seed42/selected_epoch1'),
 'type_svm':entry('非默认备选类型方法',[new+'models/type_tfidf_svm.joblib'],False,'extension_20261216/type_tfidf_svm'),
 'type_embedding_lr':entry('非默认备选类型方法',[new+'models/type_embedding_lr.joblib'],False,'extension_20261216/type_embedding_lr'),
 'legacy_predictor_code':entry('直接复用原预测类及辅助函数',[new+'predict.py',new+'common.py',new+'audit.py'],True,'extension_20261216/source_snapshot'),
 'lda':entry('不参与默认预测链；新文本推断已在旧实验验证',[runs+'20261213_topics_v3/trials/lda_k10_s42/model.joblib'],False,'topics_v3/lda_k10_s42'),
 'bertopic_main':entry('不参与默认预测链；探索性主题',[runs+'20261213_topics_v3/trials/bertopic_m25_s42_zh/model.pkl'],False,'topics_v3/bertopic_m25_s42_zh'),
 'bertopic_fine':entry('不参与默认预测链；探索性细分主题',[runs+'20261213_topics_v3/trials/bertopic_m8_s42_zh/model.pkl'],False,'topics_v3/bertopic_m8_s42_zh')}
 # SentenceTransformer tokenizer/weights also require nested module directories.
 encdir=ROOT/(base+'pretrained/paraphrase-multilingual-MiniLM-L12-v2')
 resources['semantic_encoder']['files']=[{'path':str(p.relative_to(ROOT)).replace('\\','/'),'sha256':sha(p),'bytes':p.stat().st_size} for p in sorted(encdir.rglob('*')) if p.is_file() and '__pycache__' not in p.parts]
 dump(STAGE/'model_catalog.json',{'schema_version':'d_stage1_v1','path_basis':'project root determined from this script location; relative references, no model copies','portable_standalone':False,'resources':resources,'thresholds':{'binary':.5,'type_probability':.60,'type_top2_margin':.15,'semantic_cosine':.50,'topic_top2_margin':.05},'thresholds_calibrated':False,'default_type_method':'tfidf_lr','default_topic_method':'semantic_example_retrieval','binary_vote_override':False,'human_confirmed':False})
 dump(STAGE/'environment.json',{'python':sys.version,'platform':platform.platform(),'executable':str(pathlib.Path(sys.executable).relative_to(ROOT)),'packages':{k:md.version(k) for k in ['torch','transformers','scikit-learn','sentence-transformers','numpy','scipy','joblib','bertopic','hdbscan','umap-learn']},'execution':'offline CPU deterministic encoder and BERT; no dependencies installed','absolute_paths_in_original_logs':'historical evidence only; Stage1 resolves project resources relative to location'})
 print('CATALOG_READY',len(paths),len(resources))
if __name__=='__main__':main()
