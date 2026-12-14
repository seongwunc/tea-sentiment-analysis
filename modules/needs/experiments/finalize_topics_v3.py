"""Independent v3 data/versions/metadata verification and final packaging."""
import os,json,csv,subprocess,sys,shutil,math,itertools,ast,collections
from pathlib import Path
from datetime import datetime
import numpy as np
from prepare_annotation import ROOT,read_csv,sha
from run_topics_v3 import RUN,load,dump
OLD=RUN.parent/'20261213_topics_v2';BASE=ROOT/'modules/needs/experiments'
def protected_check():
 for rel,h in load(RUN/'parent_topics_v2_manifest.json').items():assert sha(OLD/rel)==h,rel
 for name,m in load(RUN/'prior_review_audit_manifests.json').items():
  for rel,h in m.items():assert sha(RUN.parent/name/rel)==h,(name,rel)
 n=0
 for name,m in load(RUN/'classification_frozen_before.json').items():
  for rel,h in m.items():assert sha(RUN.parent/name/rel)==h;n+=1
 for rel,h in load(RUN/'protected_before.json').items():assert sha(ROOT/rel)==h,rel
 return n

def main():
 assert not (RUN/'COMPLETE.json').exists();protected_check()
 old400=read_csv(OLD/'data/legacy400_snapshot.csv');audit=read_csv(RUN/'data/corpus_audit_all400.csv');corpus=read_csv(RUN/'data/corpus.csv');excluded=read_csv(RUN/'data/excluded.csv');original={r['sentence_id']:r for r in old400};byid={r['sentence_id']:r for r in audit}
 assert len(audit)==len(original)==400 and len(corpus)==310 and len(excluded)==90
 assert len({r['doc_id'] for r in corpus})==302 and len(read_csv(RUN/'data/source_documents.csv'))==391
 for r in audit:
  sid=r['sentence_id'];old=original[sid];expected=old['need_sentence']+(']' if sid=='N0091' else '')
  assert r['original_raw_excerpt']==old['need_sentence'] and r['raw_excerpt']==expected
  assert r['legacy_type']==old['need_type_gold'] and r['legacy_topic']==old['topic_label_gold']
  assert r['doc_id']==old['doc_id']
 assert set(r['sentence_id'] for r in excluded)-set(r['sentence_id'] for r in read_csv(OLD/'data/excluded.csv'))=={'D0216-01'}
 assert 'D0216-01' not in {r['sentence_id'] for r in corpus}
 assert {r['sentence_id'] for r in corpus}|{r['sentence_id'] for r in excluded}==set(original)
 assert {r['sentence_id'] for r in corpus}.isdisjoint(r['sentence_id'] for r in excluded)
 assert {r['sentence_id'] for r in read_csv(OLD/'data/corpus.csv')}-{r['sentence_id'] for r in corpus}=={'D0216-01'}
 # Independently reconstruct historical aggregate relation and validate 400-to399 mapping.
 mapping=read_csv(RUN/'data/original400_to399_mapping.csv');assert len(mapping)==400 and len({r['original_sentence_id'] for r in mapping})==400 and len({r['historical_display_group_index'] for r in mapping})==399
 assert {r['original_sentence_id'] for r in mapping if r['original_group_excerpt_count']=='2'}=={'D0366-01','D0366-补01'}
 for r in mapping:assert r['v3_excerpt']==byid[r['original_sentence_id']]['raw_excerpt']
 revisions=read_csv(RUN/'data/revision_log.csv');assert {r['sentence_id'] for r in revisions}=={'D0216-01','N0091'}
 docs={r['doc_id']:r for r in read_csv(RUN/'data/source_documents.csv')}
 for r in revisions:
  text=docs[r['doc_id']]['text_raw'];assert text[int(r['source_char_start']):int(r['source_char_end_exclusive'])]==r['new_raw_excerpt']
  assert r['review_status']=='user_explicitly_approved_in_current_request'
 for rel,h in load(RUN/'data_snapshot_sha256.json').items():assert sha(RUN/rel)==h
 # Every pair is exact common-ID join, never positional matching with shifted rows.
 paired=read_csv(RUN/'comparison/paired_assignments_common310_all18.csv');assert len(paired)==5580
 for name in {r['trial'] for r in paired}:assert {r['sentence_id'] for r in paired if r['trial']==name}=={r['sentence_id'] for r in corpus}
 p=load(RUN/'protocol.json');op=load(OLD/'protocol.json');assert p['configs']==op['configs'] and p['selection']==op['selection'] and p['seeds']==op['seeds']
 for key in ['lda','preprocessing','coherence','diversity','stability']:assert p[key]==op[key],key
 for key in op['bertopic']:
  if key!='language':assert p['bertopic'][key]==op['bertopic'][key],key
 assert p['embedding']['model']==op['embedding']['model'] and p['embedding']['revision']==op['embedding']['revision'] and p['embedding']['source_sha256']==op['embedding']['source_sha256']
 # Saved new embeddings must match the same newly ordered canonical IDs.
 embeddings=np.load(RUN/'embeddings.npy');assert embeddings.shape==(310,384) and np.allclose(np.linalg.norm(embeddings,axis=1),1,atol=1e-5)
 comp=load(RUN/'comparison/version_comparison.json');assert comp['embedding_N0091']['max_abs_component_difference']>.01
 assert comp['embedding_unmodified_inputs_max_abs_difference']<1e-5
 # Supplementary fixed-reference NPMI independently computed from boolean memberships.
 windows=[]
 for r in corpus:
  tokens=json.loads(r['tokens_json']);windows.extend([set(tokens)] if len(tokens)<=20 else [set(tokens[i:i+20]) for i in range(len(tokens)-19)])
 assert len(windows)==323;cache={}
 def pair(a,b):
  key=tuple(sorted([a,b]))
  if key not in cache:
   aa=np.array([a in w for w in windows]);bb=np.array([b in w for w in windows]);n=len(windows);joint=int((aa&bb).sum());ca=int(aa.sum());cb=int(bb.sum())
   cache[key]=-1. if joint==0 else (1. if joint==n else math.log(joint*n/(ca*cb))/-math.log(joint/n))
  return cache[key]
 for r in read_csv(RUN/'comparison/all18_configuration_metric_deltas.csv'):
  for folder,ver in [(OLD,'v2'),(RUN,'v3')]:
   kw=load(folder/'trials'/r['trial']/'keyword_weights.json');scores=[sum(pair(a,b) for a,b in itertools.combinations([w for w,_ in words],2))/45 for words in kw.values()];score=sum(scores)/len(scores)
   assert abs(score-float(r[f'aux_{ver}_keywords_NPMI_on_fixed_v3_reference']))<1e-12
 # Verify original environment freezes and current topic lock, without installing anything.
 env={}
 for name in ['venv-bert','venv-tfidf']:
  proc=subprocess.run([str(ROOT/f'.{name}/Scripts/python.exe'),'-m','pip','freeze'],capture_output=True,text=True,encoding='utf-8');assert proc.returncode==0
  before=(BASE/f'setup_logs_topics/{name}_before.lock.txt').read_text(encoding='utf-8-sig');assert sorted(before.splitlines())==sorted(proc.stdout.splitlines())
  (RUN/'logs'/f'{name}_after.lock.txt').write_text(proc.stdout,encoding='utf-8');env[name]={'unchanged':True,'entries':len(proc.stdout.splitlines())}
 proc=subprocess.run([sys.executable,'-m','pip','freeze'],capture_output=True,text=True,encoding='utf-8');assert proc.returncode==0;assert sorted(proc.stdout.splitlines())==sorted((RUN/'requirements.lock.txt').read_text(encoding='utf-8-sig').splitlines());(RUN/'logs/topics_environment_actual.lock.txt').write_text(proc.stdout,encoding='utf-8')
 proc=subprocess.run([sys.executable,'-m','pip','check'],capture_output=True,text=True,encoding='utf-8');assert proc.returncode==0;(RUN/'logs/pip_check.txt').write_text(proc.stdout+proc.stderr,encoding='utf-8');env['topics_pip_check']=proc.stdout.strip()
 # Repeat independent primary metrics/model verification, with captured execution logs.
 cmd=[sys.executable,'-X','utf8',str(BASE/'verify_topics_v3_models.py')];start=datetime.now();proc=subprocess.run(cmd,cwd=ROOT,capture_output=True,text=True,encoding='utf-8');(RUN/'logs/independent_model_verification.stdout.txt').write_text(proc.stdout,encoding='utf-8');(RUN/'logs/independent_model_verification.stderr.txt').write_text(proc.stderr,encoding='utf-8');dump(RUN/'logs/independent_model_verification.execution.json',{'command':cmd,'returncode':proc.returncode,'start':start.isoformat(),'end':datetime.now().isoformat()});assert proc.returncode==0,proc.stderr
 from openpyxl import load_workbook
 wb=load_workbook(RUN/'review/topics_v3_新主题与原句对应_待人工签核.xlsx',read_only=True);assert [s.max_row-1 for s in wb]==[30,18,2];sheet=wb['v3主题待签核30项'];vals=list(sheet.values);headers=vals[0]
 for row in vals[1:]:
  d=dict(zip(headers,row));assert not d['human_decision'] and not d['human_reviewer'] and not d['human_comment']
 wb.close()
 assert len(read_csv(RUN/'review/prior33_reviews_topics_v2_only.csv'))==33
 evidence=read_csv(RUN/'comparison/prior18_evidence_v3_locations.csv');assert len(evidence)==18 and all(r['v3_human_signoff']=='pending' for r in evidence)
 from PIL import Image
 pngs=[]
 for path in (RUN/'visualizations').glob('*.png'):
  with Image.open(path) as im:im.verify()
  pngs.append(path.name)
 html=RUN/'visualizations/topics_v3_主题交互浏览.html';assert html.stat().st_size>1000000 and 'plotly.js' in html.read_text(encoding='utf-8')
 for filename in ['prepare_topics_v3.py','run_topics_v3.py','advance_topics_v3.py','summarize_topics_v3.py','verify_topics_v3_models.py','compare_topics_v2_v3.py','report_topics_v3.py','finalize_topics_v3.py','prepare_annotation.py']:
  target=RUN/'code'/filename
  if target.exists():assert sha(target)==sha(BASE/filename),filename
  else:shutil.copy2(BASE/filename,target)
 shutil.copytree(BASE/'setup_logs_topics_v3/executions',RUN/'logs/executions')
 dump(RUN/'environment_verification.json',env)
 verification={'status':'PASS','models':18,'canonical_corpus_rows':310,'source_docs':302,'full_audit_rows':400,'full_sources_preserved':391,'excluded':{'short':89,'scope':1},'vocabulary':783,'NPMI_windows':323,'new_embedding_shape':[310,384],'all310_encoder_inputs_recomputed':True,'historical400_to399_mapping_verified':True,'only_N0091_raw_text_changed_by_one_closing_bracket':True,'original_need_type_topic_labels_unchanged':True,'topic_fitting_evaluation_AST_matches_parent':True,'NPMI_primary_all18_and_seed_stability_independent_verification':'PASS','common_reference_NPMI_all36_keyword_sets_independently_verified':True,'paired_common_ID_rows':5580,'old33_reviews_versioned_topics_v2':True,'new30_human_signoff_fields_blank':True,'original18_quotes_retained':True,'old_topics_files_unchanged':300,'classification_files_unchanged':681,'protected_files_unchanged':16,'prior_review_and_audit_unchanged':True,'independent250_contents_opened':False,'pngs_verified':pngs,'local_no_paid_API':True,'environment':env}
 dump(RUN/'final_verification.json',verification)
 # Handoff records results, not inferred human theme approval.
 context=ROOT/'PROJECT_CONTEXT_FOR_CODEX.md';oldhash=sha(context);text=context.read_text(encoding='utf-8');assert '## 45.' not in text
 text+='''\n## 45. 2026-12-13 topics_v3正式修订与18组固定重跑全部完成\n\n- 用户明确批准：D0216-01在新主题语料排除（不属于当前消费者产品、购买及服务体验需求范围），原400审计/旧痛点服务改进标签/来源全文保留；N0091只在末尾[哭惹R补]，不改其他字。新run modules/needs/experiments/runs/20261213_topics_v3/，主报告“D模块_topics_v3与v2主题实验版本差异报告.md”。原v2全部300文件、先前预审/专项核查、681分类文件/16页面数据哈希不变；805分类与26正式主题不改，独立250正文/答案不读。\n- 实际重新预处理310摘录/302来源文档、783词、323NPMI窗口，完整400=310纳入+89原短段排除+1范围排除；391源文不删除。喜茶51/蜜雪69/霸王58/茉莉61/一点点71，来源对齐异常0、精确/0.9近重复0、仅组ID核验封存交集0。data/revision_log.csv记录2项旧新值/原文偏移/理由/用户本轮批准状态；不是对新主题代填人工签核。original400_to399_mapping.csv400映射行/399历史展示组复算，D0366两摘录展示合并、建模分别保留。399展示不是310+90分母。\n- 全310句向量重新编码，310×384 FP32/CUDA归一化，无截断/分块，不复用v2缓存，固定MiniLM revision e8f8c211226b894fcb81acc59f3b34ba3efd5f42；2.732秒含加载、GPU allocated540476928字节。18组配置/种子/评分/选择全部不变，clean/norm/embed/trial/NPMI等函数与v2 AST核验相同。初始化保存语料后缺BASE变量失败、报告绘图缺np导入等技术问题修复留日志，未重训覆盖任何模型或调整参数。\n- 已完成LDA9+BER9全部有效训练及重载独立验证。v3主选LDA K10 seed42（原v2 K14），10主题、NPMI=-.568662062、多样性=.72、0离群；BER主选min25 seed42，4主题（原3）、NPMI=-.499753966、多样性=.95、79/310离群25.4839%。辅助min8 seed42为16主题、NPMI=-.580109379、多样性=.95625、51/310离群16.4516%。全18配置新旧指标、keywords/代表句/分配/模型/时间/RSS均保留。v3主BER NPMI高于LDA，但所有分数仍负，不能据清理后分数称模型能力提升。\n- v3跨seed关键词Jaccard LDA10=.210375612、BER25=.435770248、BER8=.409957025；相应全ARI=.015419267/.434100177/.470970136。主BER稳定性低于v2，不能只看四个主题数一致。模型拟合保存LDA~.8-.95s、BER~19.5-20.4s；BER区间含方法导入/UMAP首次编译，解释区别保留。原依赖环境freeze未变、pip check通过。\n- 新旧比较以共同310ID联接，5580配对行；Hungarian成员重叠和关键词匹配+全部非零重叠保存，自动映射不是人工语义确认。主指标各自语料窗口324→323，另独立复算新旧全部36组关键词在固定v3参考上的NPMI作附加诊断，不能消除训练语料/主题数差异。未增加仅排除/仅修复的训练消融，因此BER变化不能单因果归于表情；LDA词袋中N0091不变，变化来自D0216排除及词表重新拟合。\n- N0091同配置seed42：BER8 T5→T6，为重叠对应质地簇；BER25 T1→T0也对应。不同种子有转离群，完整18组对照保留；不能保证修复无影响。原18证据全部原句未变：异味T9→T12、质地T5→T6、睡眠T14→T7，甜度T3/少冰T8/回归T2/价格T0仍见。缺勺子仍单例，新T14含腹泻词但原句混杂，不新增医学/新需求断言。主要细分线索未推翻，主题边界和主选配置改变。\n- v2原33审阅与回传预审显式标topics_v2留存，不迁移为v3签核。review/topics_v3_新主题与原句对应_待人工签核.xlsx新30项（LDA10+BER4+辅助16）、18证据和2项已批准语料修订。新主题human_decision/reviewer/comment全部空白，助手仅定性暂名/说明；未新增人工确认结果。建议26正式主题继续系统口径，v3BER16离线辅助，LDA课程对照。待人工复核混杂/甜度相反方向/离群小众需求；未证明26类外全新大类。\n- prepare_topics_v3/run_topics_v3/advance_topics_v3训练与日志；summarize_topics_v3汇总；verify_topics_v3_models独立窗口NPMI/多样性/离群、ARI计数/关键词匹配、9LDA完整概率transform及9BER fitted属性重载；compare_topics_v2_v3版本关系；report_topics_v3独立PNG/SVG/交互HTML和新审阅；finalize_topics_v3复算数据修订/400→399映射/附加共同参考指标、旧hash/环境/空签核/文件可读性并归档。最终COMPLETE/verification/manifest保存。未改D页面，机会图仍需正式B情感与竞品证据，独立250仍封存。\n'''
 context.write_text(text,encoding='utf-8');dump(RUN/'handoff_update.json',{'section':45,'before_sha256':oldhash,'after_sha256':sha(context),'recorded':datetime.now().isoformat()})
 protected_check();dump(RUN/'COMPLETE.json',{'status':'TOPICS_V3_COMPLETE_VERIFIED','time':datetime.now().isoformat(),'all18_models_completed':True,'selected':load(RUN/'selection.json')['selected'],'manual_v3_theme_signoff':'pending; not fabricated','user_approved_data_changes':2,'independent_test_used':False})
 manifest={str(p.relative_to(RUN)):sha(p) for p in RUN.rglob('*') if p.is_file() and p.name!='final_artifact_sha256.json'};dump(RUN/'final_artifact_sha256.json',manifest)
 for rel,h in manifest.items():assert sha(RUN/rel)==h
 print(json.dumps({'status':'FINAL_PASS','files_hashed':len(manifest),'models':18,'data_n':310,'human_fields_blank':30,'prior_artifacts_unchanged':True,'context_section':45},ensure_ascii=False))
if __name__=='__main__':main()
