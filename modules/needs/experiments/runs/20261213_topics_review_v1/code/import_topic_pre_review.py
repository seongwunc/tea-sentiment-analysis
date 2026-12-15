"""Import user-returned topic pre-review without upgrading it to human gold."""
import csv,json,re,shutil,hashlib,collections
from pathlib import Path
from datetime import datetime
from openpyxl import load_workbook,Workbook
from openpyxl.styles import Font,PatternFill,Alignment
from openpyxl.worksheet.datavalidation import DataValidation
ROOT=Path(__file__).resolve().parents[3];BASE=ROOT/'modules/needs/experiments';OLD=BASE/'runs/20261213_topics_v2';OUT=BASE/'runs/20261213_topics_review_v1'
SOURCE=Path(r'C:\Users\wongc\Downloads\主题语义与原句证据_逐条预审已填写.xlsx')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return list(csv.DictReader(p.open(encoding='utf-8-sig')))
def dump(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def write(p,rs):
 with p.open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rs[0]));w.writeheader();w.writerows(rs)
def wbrows(s):
 values=list(s.values);headers=values[0];assert len(set(headers))==len(headers)
 return [dict(zip(headers,r)) for r in values[1:]]
def main():
 assert not OUT.exists(),'Do not overwrite review history';OUT.mkdir();(OUT/'source').mkdir();(OUT/'code').mkdir()
 oldmanifest=json.loads((OLD/'final_artifact_sha256.json').read_text(encoding='utf-8'))
 for rel,h in oldmanifest.items():assert sha(OLD/rel)==h,rel
 sourcehash=sha(SOURCE);shutil.copy2(SOURCE,OUT/'source'/SOURCE.name);shutil.copy2(__file__,OUT/'code'/Path(__file__).name)
 original=load_workbook(OLD/'review/主题语义与原句证据_待组员签核.xlsx',data_only=False);returned=load_workbook(SOURCE,data_only=False)
 assert original.sheetnames==returned.sheetnames
 changes=[];sheets={}
 for s in returned:
  old=original[s.title];assert (s.max_row,s.max_column)==(old.max_row,old.max_column)
  assert [c.value for c in s[1]]==[c.value for c in old[1]]
  for row in s.iter_rows(min_row=2):
   for c in row:
    assert c.data_type!='f','No formulas expected'
    before=old.cell(c.row,c.column).value
    if c.value!=before:
     field=s.cell(1,c.column).value;assert field in ({'human_label','human_comment'} if s.title=='逐主题审阅' else {'caution'}),(s.title,field)
     changes.append({'sheet':s.title,'excel_row':c.row,'field':field,'before':before,'after':c.value})
  sheets[s.title]=wbrows(s)
 topics=sheets['逐主题审阅'];evidence=sheets['需求原句证据'];assert len(topics)==33 and len(evidence)==18
 corpus={r['sentence_id']:r for r in read(OLD/'data/corpus_audit_all400.csv')};docs={r['doc_id']:r for r in read(OLD/'data/source_documents.csv')}
 suggestions=[];references=[]
 for r in topics:
  assert r['human_label'] in {'同意','需修改','不确定'}
  assert 'AI辅助预审' in r['human_comment'] and '待组员签核' in r['human_comment']
  assert r['human_signoff_status']=='待组员人工签核'
  reps=read(OLD/'trials'/r['trial']/'representatives.csv');repids={x['sentence_id'] for x in reps if int(x['topic_id'])==r['topic_id']}
  match=re.search('建议[“「](.*?)[”」]',r['human_comment'])
  suggestions.append({'trial':r['trial'],'topic_id':r['topic_id'],'assigned_texts':r['assigned_texts'],'original_label':r['proposed_label'],'original_clarity':r['semantic_clarity'],'returned_pre_review_label':r['human_label'],'suggested_label':match.group(1) if match else '', 'returned_comment':r['human_comment'],'provenance':'returned workbook explicitly marked AI-assisted pre-review; not final human signoff','review_status':'pending_human_signoff','final_human_decision':'','final_human_name':'','final_human_comment':''})
  # Comments sometimes cite shortened D0216 IDs; validate prefix against corpus.
  for citation in re.findall(r'(?<![A-Z0-9])(?:D\d{4}(?:-(?:补)?\d{2})?|N\d{4})',r['human_comment']):
   found=[sid for sid in corpus if sid==citation or sid.startswith(citation+'-')];assert found,(r['trial'],citation)
   references.append({'trial':r['trial'],'topic_id':r['topic_id'],'citation':citation,'matched_ids':'|'.join(found),'among_saved_representatives':any(sid in repids for sid in found)})
 for r in evidence:
  c=corpus[r['sentence_id']]
  for key in ['doc_id','corpus_group_id','brand_primary','raw_excerpt']:assert r[key]==c[key]
  assert r['human_confirmed_new_theme']=='NO; pending review'
 write(OUT/'topic_pre_review_import.csv',suggestions);write(OUT/'evidence_pre_review_import.csv',evidence);write(OUT/'cell_changes.csv',changes);write(OUT/'comment_reference_checks.csv',references)
 priority=[]
 for sid,issue,advice in [('D0216-01','任务范围边界：职场骚扰讨论是否属于消费者需求','原句主要为职场/员工权益讨论；来源全文提及品牌门店，但不能据品牌出现认定消费需求。建议候选新版排除或单列品牌社会议题；本次不改旧标签及模型。'),('N0091','摘录末尾表情标记不完整','来源原文完整为[哭惹R]，摘录截为[哭惹R；属字符边界问题，负面口味/配料语义仍可对齐。建议候选新版修复边界，需保留修订记录；不改本轮快照。')]:
  c=corpus[sid];d=docs[c['doc_id']];priority.append({'sentence_id':sid,'doc_id':c['doc_id'],'brand':c['brand_primary'],'issue':issue,'old_label':c['legacy_topic'],'old_review_status':c['legacy_review_status'],'excerpt':c['raw_excerpt'],'source_full_text':d['text_raw'],'assistant_advice':advice,'human_decision':'','human_comment':''})
 write(OUT/'priority_source_review.csv',priority)
 # Carry all pending decisions explicitly; prefilled human_label is never treated as a signed decision.
 ew=[]
 for r in evidence:ew.append({**r,'final_human_decision':'','final_human_name':'','final_human_comment':''})
 wb=Workbook();wb.remove(wb.active)
 for title,rs in [('优先核对2条',priority),('主题最终签核33项',suggestions),('原句证据最终签核18条',ew)]:
  ws=wb.create_sheet(title);ws.append(list(rs[0]))
  for row in rs:ws.append([row[k] for k in rs[0]])
  ws.freeze_panes='C2';ws.auto_filter.ref=ws.dimensions
  for c in ws[1]:c.fill=PatternFill('solid',fgColor='244563');c.font=Font(color='FFFFFF',bold=True)
  for col in ws.columns:
   ws.column_dimensions[col[0].column_letter].width=25
   for c in col[1:]:c.alignment=Alignment(wrap_text=True,vertical='top')
  for i in range(2,ws.max_row+1):ws.row_dimensions[i].height=90
  fields=list(rs[0])
  for key in ['excerpt','source_full_text','returned_comment','raw_excerpt','assistant_advice','caution']:
   if key in fields:ws.column_dimensions[ws.cell(1,fields.index(key)+1).column_letter].width=65
  field='human_decision' if title=='优先核对2条' else 'final_human_decision';idx=fields.index(field)+1
  options='保留,排除,需上下文' if title=='优先核对2条' else ('接受原解释,接受建议修改,另行修改,不确定' if title=='主题最终签核33项' else '支持且范围合适,需修改解释,需上下文,不支持')
  dv=DataValidation(type='list',formula1='"'+options+'"');ws.add_data_validation(dv);letter=ws.cell(1,idx).column_letter;dv.add(f'{letter}2:{letter}{ws.max_row}')
  for row in ws.iter_rows(min_row=2):
   for c in row:
    if ws.cell(1,c.column).value in ['final_human_decision','final_human_name','final_human_comment','human_decision','human_comment']:c.fill=PatternFill('solid',fgColor='FFF2CC')
 wb.save(OUT/'主题预审回收_最终签核与2条重点核对.xlsx')
 counts=dict(collections.Counter(r['human_label'] for r in topics));by_model={name:dict(collections.Counter(r['human_label'] for r in topics if r['trial']==name)) for name in sorted({r['trial'] for r in topics})}
 result={'status':'PASS_IMPORT_NOT_FINAL_HUMAN_SIGNOFF','source_path':str(SOURCE),'source_sha256':sourcehash,'source_bytes':SOURCE.stat().st_size,'source_mtime':datetime.fromtimestamp(SOURCE.stat().st_mtime).isoformat(),'review_import_time':datetime.now().isoformat(),'topic_rows':33,'evidence_rows':18,'changed_cells':len(changes),'changed_field_counts':dict(collections.Counter(x['sheet']+'/'+x['field'] for x in changes)),'pre_review_decisions':counts,'by_model':by_model,'explicit_AI_pending_marks_on_all33':True,'final_human_signoffs_verified':0,'evidence_identity_text_unchanged':True,'all_referenced_IDs_exist':True,'priority_source_ids':['D0216-01','N0091'],'independent_test_opened':False,'models_retrained':False,'original_topic_artifact_files_unchanged':len(oldmanifest)}
 dump(OUT/'import_verification.json',result)
 # A revised report is a new file, with original report and all model scores preserved.
 text=(OLD/'D模块_LDA与BERTopic主题挖掘对比报告.md').read_text(encoding='utf-8')
 clarification='''\n**计数口径补充（本次预审回收版）：400段是原始摘录单位。展示路径将其中两段合并为一条，得到399条展示记录；建模路径直接筛选聚合前400段，得到311段纳入＋89段排除。311＋89的分母是400，不能写成399。被展示合并的D0366-01和D0366-补01均分别参与建模，来自同一文档n_6a858b3e0000000032022b91，文本不同。**\n'''
 marker='## 1. 语料审查与边界\n';assert marker in text;text=text.replace(marker,marker+clarification,1)
 text+='''\n## 9. 回传预审及新增语料风险说明\n\n本次回传Excel中33项human_label虽然已填写，但全部human_comment注明“AI辅助预审建议，待组员签核”，human_signoff_status仍待组员人工签核；18条证据也仍标pending review。因此仅归档为AI辅助预审，不计作最终人工签核或人工主题质量成绩。17同意/15需修改/1不确定只是预审分布，不是17个正式可用主题。建议名称另存候选，未写回原26主题或模型分配。\n\n新增发现D0216-01确有领域范围疑点：它主要讨论职场骚扰，源文提及品牌门店，但摘录不明确是消费者消费体验需求。旧标签为服务改进、人工确认范围不清；建议在候选新语料版本人工决定排除或单列社会议题。它已进入本轮311段，因此本轮存在至少一条任务范围存疑文本，不能宣称语料全部相关。未删除该条重算/重训，本报告所有18组成绩继续如实反映含该记录的原311段。若后续确认清理，应冻结新语料并在新run对LDA/BERTopic统一重跑，不能沿用旧成绩假称清理后结果。\n\nN0091已回查源文：原文有完整[哭惹R]，摘录末尾仅截为[哭惹R，属于字符边界缺失；主要需求语义仍有源文支持。建议未来语料版本修复或清理标记，保留修订日志，当前原始摘录及模型未修改。两个问题均列入priority_source_review.csv及最终签核Excel。\n'''
 (OUT/'D模块_主题实验报告_计数澄清与预审回收版.md').write_text(text,encoding='utf-8')
 report=f'''# 主题预审回收核对报告\n\n成功读取用户提供的Excel，33主题/18证据均与原记录对应。仅修改33项human_label、33项human_comment及18项caution，共84格；模型ID、主题ID、分配数量、原句、文档ID、关键词、旧类与原审阅状态均未变。\n\n预审意见：{counts}。所有33项均明确标注AI辅助预审且待签核，最终人工签核未能确认，不能将human_label列名当作人类标注来源证明。18条原句内容、ID及来源保持一致，未批准任何全新主题。\n\n重点核对D0216-01任务范围与N0091残缺表情边界；详细源文与建议在priority_source_review.csv和Excel。用户原文件只读归档，不覆盖。\n\n建议的15项改名保存在topic_pre_review_import.csv，属于候选描述，不改模型分配/旧26主题。总体保持原26类系统主口径、BER16离线辅助、LDA对照。最终签核文件黄色空栏由真实审阅者填写，旧AI预审选择已单独保留，不自动复制为最终决定。\n\n本次未训练、未读独立250、未改D页面。原主题run {len(oldmanifest)}文件哈希核验不变。另存修订报告补清400→311+89、400→399的两路径计数，记录D0216语料范围风险，不覆盖历史报告。\n'''
 (OUT/'主题预审回收核对报告.md').write_text(report,encoding='utf-8')
 # Roundtrip workbook and imports; frozen original is rechecked after all work.
 new=load_workbook(OUT/'主题预审回收_最终签核与2条重点核对.xlsx',read_only=True)
 assert [(s.title,s.max_row-1) for s in new]==[('优先核对2条',2),('主题最终签核33项',33),('原句证据最终签核18条',18)]
 for name in ['主题最终签核33项','原句证据最终签核18条']:
  rr=wbrows(new[name]);assert all(not x['final_human_decision'] and not x['final_human_name'] for x in rr)
 new.close();assert sha(SOURCE)==sourcehash
 for rel,h in oldmanifest.items():assert sha(OLD/rel)==h,rel
 context=ROOT/'PROJECT_CONTEXT_FOR_CODEX.md';ct=context.read_text(encoding='utf-8');assert '## 43.' not in ct
 ct+='''\n## 43. 2026-12-13 主题预审Excel回收核对（仍待最终人工签核）\n\n- 用户回传Downloads/主题语义与原句证据_逐条预审已填写.xlsx，归档新run modules/needs/experiments/runs/20261213_topics_review_v1/，source快照和SHA256留存。33主题、18证据齐全；仅human_label33/human_comment33/caution18共84格变更，ID/原句/模型信息未改。预审17同意/15需修改/1不确定；所有意见仍注明AI辅助预审待组员签核、原状态也未改变，因此不能算最终人工审核或主题金标准，回传本身不抹去AI来源。\n- import_topic_pre_review.py验证、归档、生成候选描述及原句检查记录，不改模型或前端；新Excel“主题预审回收_最终签核与2条重点核对.xlsx”含2重点、33主题、18证据，最终人工决定/姓名留空，旧预审另列保留。用户原Excel未改。\n- 回查D0216-01，原句主要职场骚扰/权益议题，源文虽提品牌门店，是否消费需求范围存疑；已进入原311语料，需人工决定候选新版排除或单列。原服务改进旧标签人工确认范围不清，不擅改。本轮模型指标仍含此条，不得称为清理后结果；确认清理须新语料新run两方法统一重跑。\n- N0091源文[哭惹R]完整、摘录仅[哭惹R，属字符边界问题，语义有源文支持；候选新版可修复并记日志，不改旧快照。两条来源全文和意见已保存。\n- 另存“D模块_主题实验报告_计数澄清与预审回收版.md”：400原摘录分别走展示合并→399条、建模筛选→311+89段；D0366-01与D0366-补01展示合并但分别纳入建模，不能用399作311+89的分母。补充D0216相关性风险及AI预审来源。旧报告/300文件原主题run哈希不变，无训练/独立测试/页面改动。\n'''
 context.write_text(ct,encoding='utf-8');dump(OUT/'handoff_update.json',{'section':43,'context_sha256':sha(context)})
 dump(OUT/'final_artifact_sha256.json',{str(p.relative_to(OUT)):sha(p) for p in OUT.rglob('*') if p.is_file()})
 print(json.dumps(result,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
