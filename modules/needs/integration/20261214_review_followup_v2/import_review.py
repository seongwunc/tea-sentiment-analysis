from pathlib import Path
import csv,json,hashlib,datetime,shutil,re,sys,collections,importlib.util
from openpyxl import load_workbook,Workbook
from openpyxl.styles import PatternFill,Font,Alignment
BASE=Path(__file__).resolve().parent;ROOT=BASE.parents[3];PREV=BASE.parent/'20261213_cross_module_v1'
SOURCE=Path(r'C:\Users\wongc\Downloads\跨模块衔接_topics_v3_T14与其余14主题_审阅意见已补齐.xlsx')
ORIGINAL=PREV/'review/跨模块衔接_主题签核待办与T14完整8段.xlsx'
if (BASE/'COMPLETE.json').exists():raise SystemExit('Completed review import exists; create next version.')
for d in ['sources','data','review','reports']:(BASE/d).mkdir(exist_ok=True)
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 return h.hexdigest()
def js(p):return json.loads(p.read_text(encoding='utf-8'))
def dump(p,d):p.write_text(json.dumps(d,ensure_ascii=False,indent=2,default=str),encoding='utf-8')
def csvread(p):
 with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def csvwrite(p,rows,fields=None):
 fields=fields or list(rows[0])
 with p.open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)
def sv(v):return '' if v is None else str(v)
def sheetrows(s):
 rows=list(s.values);return [dict(zip(rows[0],r)) for r in rows[1:] if any(v is not None for v in r)]
# Verify frozen files using existing read-only helper, without invoking its write mode.
spec=importlib.util.spec_from_file_location('frozen_guard',PREV/'protect.py');guard=importlib.util.module_from_spec(spec);spec.loader.exec_module(guard)
before=guard.check();assert before['status']=='PASS',before['mismatches']
dump(BASE/'protection_before.json',before)
previous_hashes={str(p.relative_to(PREV)):sha(p) for p in PREV.rglob('*') if p.is_file()}
dump(BASE/'prior_interface_sha256_before.json',previous_hashes)
shutil.copy2(SOURCE,BASE/'sources'/SOURCE.name)
u=load_workbook(SOURCE,data_only=False);o=load_workbook(ORIGINAL,data_only=False)
assert u.sheetnames==o.sheetnames
changes=[];forbidden=[]
allowed={u.worksheets[0].title:{'human_signoff_status','human_decision','human_reviewer','human_comment','normalized_review_state','human_review_date','review_attribution','review_date_status'},u.worksheets[1].title:{'human_member_decision','human_member_reviewer','human_member_comment','human_member_review_date'}}
allowed[u.worksheets[4].title]={'reason','required_action'}
for us,os in zip(u,o):
 assert (us.max_row,us.max_column)==(os.max_row,os.max_column)
 h=[c.value for c in us[1]]
 for row in us:
  for c in row:
   old=os.cell(c.row,c.column).value
   if c.value!=old:
    change={'sheet':us.title,'cell':c.coordinate,'field':sv(h[c.column-1]),'old_value':sv(old),'new_value':sv(c.value)};changes.append(change)
    if c.row==1 or change['field'] not in allowed.get(us.title,set()):forbidden.append(change)
csvwrite(BASE/'review/cell_changes.csv',changes,['sheet','cell','field','old_value','new_value'])
assert not forbidden,forbidden
rawtopics=sheetrows(u.worksheets[0]);oldtopics=sheetrows(o.worksheets[0]);members=sheetrows(u.worksheets[1])
assert len(rawtopics)==30 and len(members)==8
oldmap={(sv(r['trial']),sv(r['topic_id'])):r for r in oldtopics}
assert {(sv(r['trial']),sv(r['topic_id'])) for r in rawtopics}==set(oldmap)
source_sha=sha(SOURCE);received=datetime.datetime.now().astimezone().isoformat(timespec='seconds')
topics=[];proposals=[];wait=[]
for r in rawtopics:
 row={k:sv(v) for k,v in r.items()};k=(row['trial'],row['topic_id']);old=oldmap[k]
 detailed=all(row[x].strip() for x in ['human_decision','human_reviewer','human_comment'])
 pending=('待确认' in row['human_reviewer'] or 'pending_personal_signoff' in row['normalized_review_state'] or '待确认' in row['human_signoff_status'])
 state='review_content_complete_pending_personal_signoff' if detailed and pending else 'reviewed_revision_pending_application' if detailed and row['human_decision']=='需修改' else 'reviewed_agree_with_comment_scope' if detailed and row['human_decision']=='同意' else 'reviewed_uncertain' if detailed else 'incomplete_review_content'
 row.update({'returned_normalized_review_state':row['normalized_review_state'],'review_state_current':state,'review_is_finally_confirmed':str(detailed and not pending).lower(),'import_source_path':str(SOURCE),'import_source_sha256':source_sha,'import_received_at':received,'import_scope':'review_only_no_model_or_annotation_update','review_identity_status':'self_reported_pending_confirmation' if pending else 'self_reported_user_returned','prior_review_source_dependency_id':row['review_source_dependency_id'],'review_source_dependency_id':'USER_REVIEW_V2_'+source_sha[:16]})
 topics.append(row)
 if pending:wait.append({'item_id':f'SIGN_{k[0]}_{k[1]}','owner':'D','status':'pending_personal_signoff','reason':'意见完整，但本人（待确认）/pending_personal_signoff仍存在','trial':k[0],'topic_id':k[1],'sentence_id':'','next_action':'本人确认后在新回传中明确已确认；不需要重新编写已有意见'})
 if row['human_decision']=='需修改':
  m=re.search(r'建议(?:名称)?改为[“\"]([^”\"]+)[”\"]',row['human_comment'])
  proposals.append({'corpus_version':'topics_v3','trial':k[0],'topic_id':k[1],'frozen_proposed_label':row['proposed_label'],'suggested_label_from_comment':m.group(1) if m else '', 'source_human_comment':row['human_comment'],'source_reviewer':row['human_reviewer'],'review_state_current':state,'application_status':'unapplied_overlay_proposal_only','model_membership_changed':'false','formal26_changed':'false'})
  wait.append({'item_id':f'OVERLAY_{k[0]}_{k[1]}','owner':'D','status':'proposal_not_applied','reason':'需修改的语义名称/范围只另存建议，未改冻结结果','trial':k[0],'topic_id':k[1],'sentence_id':'','next_action':'签核后整理语义说明overlay；不改模型簇或26正式类'})
csvwrite(BASE/'data/topic_review_overlay_v2.csv',topics)
csvwrite(BASE/'data/semantic_revision_proposals_v2.csv',proposals)
memout=[]
previous_members={r['sentence_id']:r for r in csvread(PREV/'data/d_T14_all8_members.csv')}
for r in members:
 row={k:sv(v) for k,v in r.items()};id=row['sentence_id'];prior=previous_members[id]
 for field in prior:
  if not field.startswith('human_member_'):assert row[field]==prior[field],(id,field)
 detailed=all(row[x].strip() for x in ['human_member_decision','human_member_reviewer','human_member_comment']);pending='待确认' in row['human_member_reviewer']
 row.update({'member_review_content_complete':str(detailed).lower(),'member_signoff_state':'pending_personal_signoff' if pending else 'self_reported_reviewed','member_decision_scope':'semantic evidence interpretation only; not has_need_gold or frozen topic reassignment','import_source_sha256':source_sha,'import_received_at':received})
 memout.append(row)
 wait.append({'item_id':'T14_MEMBER_'+id,'owner':'D','status':'pending_personal_signoff' if pending else 'reviewed','reason':row['human_member_comment'],'trial':row['trial'],'topic_id':'14','sentence_id':id,'next_action':'确认此条意见；不改原分类标签；D0234-01可保留不确定' if row['human_member_decision']=='不确定' else '本人确认已有意见，不需要擅自消除需修改/不确定'})
csvwrite(BASE/'data/T14_member_review_v2.csv',memout)
# Reconcile previous TODO rows; completion of review content is distinct from final signoff.
priorpending=csvread(PREV/'reports/pending_items.csv');todo=[]
for r in priorpending:
 row=dict(r);id=row['item_id']
 if id.startswith('REVIEW_'):
  row['current_status']='review_content_completed_personal_signoff_pending'
  row['current_next_action']='原空白意见已补齐，保留待本人确认；不再要求重填意见'
 elif id.startswith('RENAME_'):
  row['current_status']='proposal_retained_unapplied';row['current_next_action']='合并到本版15项语义修订提案，冻结成果不变'
 else:
  row['current_status']='still_pending';row['current_next_action']=row['required_action']
 todo.append(row)
csvwrite(BASE/'reports/prior27_items_reconciled.csv',todo)
# All18 evidence sheet and other-team pending statuses are untouched in this return.
returnedtodo=sheetrows(u.worksheets[4]);csvwrite(BASE/'review/returned_pending_items_verbatim.csv',[{k:sv(v) for k,v in r.items()} for r in returnedtodo])
old18=sheetrows(o.worksheets[3]);new18=sheetrows(u.worksheets[3]);assert old18==new18
csvwrite(BASE/'data/prior18_evidence_unchanged.csv',[{k:sv(v) for k,v in r.items()} for r in new18])
for r in priorpending:
 if r['owner']!='D':wait.append({'item_id':r['item_id'],'owner':r['owner'],'status':'still_pending','reason':r['reason'],'trial':'','topic_id':'','sentence_id':'','next_action':r['required_action']})
wait.append({'item_id':'D_EVIDENCE18','owner':'D','status':'still_pending_not_inferred_from_topic_review','reason':'原18证据仍pending，回传未修改','trial':'','topic_id':'','sentence_id':'','next_action':'正式使用逐句证据时另行确认，不能用主题签核代替'})
wait.append({'item_id':'D_NEED_BRAND','owner':'D','status':'still_not_annotated','reason':'需求涉及品牌仍未独立标注','trial':'','topic_id':'','sentence_id':'','next_action':'需要按需求品牌统计时另行确认；保持空数组'})
csvwrite(BASE/'reports/current_pending_items.csv',wait)
# An easy next-return workbook preserves all original content and adds current audit states.
book=Workbook();book.remove(book.active)
def add(name,rows):
 s=book.create_sheet(name);h=list(rows[0]);s.append(h)
 for r in rows:s.append([r.get(k,'') for k in h])
 s.freeze_panes='C2';s.auto_filter.ref=s.dimensions
 for c in s[1]:c.font=Font(bold=True,color='FFFFFF');c.fill=PatternFill('solid',fgColor='164B3B')
 for i,k in enumerate(h,1):
  s.column_dimensions[s.cell(1,i).column_letter].width=65 if any(t in k for t in ['comment','text','excerpt','reason','action']) else 28
  for j in range(2,s.max_row+1):
   c=s.cell(j,i);c.alignment=Alignment(wrap_text=True,vertical='top')
   if c.data_type=='f':c.data_type='s'
   if ('reviewer' in k or 'signoff' in k or 'state' in k) and ('待确认' in str(c.value) or 'pending' in str(c.value)):c.fill=PatternFill('solid',fgColor='FFF2CC')
 for j in range(2,s.max_row+1):s.row_dimensions[j].height=100
add('30主题意见与当前确认状态',topics);add('T14完整8段与意见',memout);add('15项语义修订提案未应用',proposals);add('仍需确认事项',wait)
book.save(BASE/'review/审阅回收核验_30主题与T14待本人确认.xlsx')
summary={'source_path':str(SOURCE),'source_sha256':source_sha,'parent_interface_version':'20261213_cross_module_v1','import_version':BASE.name,'topic_rows':len(topics),'topic_decisions':dict(collections.Counter(r['human_decision'] for r in topics)),'complete_topic_review_content':sum(all(r[k] for k in ['human_decision','human_reviewer','human_comment']) for r in topics),'topic_final_confirmation_pending':sum(r['review_is_finally_confirmed']=='false' for r in topics),'topic_self_reported_confirmed_carried_forward':sum(r['review_is_finally_confirmed']=='true' for r in topics),'T14_member_rows':len(memout),'T14_member_decisions':dict(collections.Counter(r['human_member_decision'] for r in memout)),'T14_member_final_confirmation_pending':sum(r['member_signoff_state']=='pending_personal_signoff' for r in memout),'semantic_revision_proposals':len(proposals),'cell_changes':len(changes),'forbidden_source_changes':len(forbidden),'human_dates_inferred':False,'frozen_experiments_modified':False,'test250_content_read':False}
dump(BASE/'import_summary.json',summary)
# Independently re-read CSV/workbook and byte hashes before completion.
checks=[]
def check(v,name):checks.append({'check':name,'passed':bool(v)});assert v,name
rt=csvread(BASE/'data/topic_review_overlay_v2.csv');rm=csvread(BASE/'data/T14_member_review_v2.csv')
check(len(rt)==30 and len({(r['trial'],r['topic_id']) for r in rt})==30,'30unique topic rows')
check(collections.Counter(r['human_decision'] for r in rt)==collections.Counter({'同意':15,'需修改':15}),'15agree15modify')
check(sum(r['review_is_finally_confirmed']=='false' for r in rt)==15,'15pending topics not auto signed')
check(len(rm)==8 and {r['sentence_id'] for r in rm}==set(previous_members),'all8T14same member IDs')
check(collections.Counter(r['human_member_decision'] for r in rm)==collections.Counter({'同意':5,'需修改':2,'不确定':1}),'T14decisions5agree2modify1uncertain')
check(all(r['member_signoff_state']=='pending_personal_signoff' for r in rm),'all8member confirmations pending')
check(next(r for r in rm if r['sentence_id']=='D0234-01')['human_member_decision']=='不确定','D0234uncertain preserved')
check(any('万幸没腹泻' in r['raw_excerpt_complete_stored'] for r in rm),'negated diarrhea quote unchanged')
check(sha(BASE/'sources'/SOURCE.name)==sha(SOURCE),'source workbook bytecopy')
wb=load_workbook(BASE/'review/审阅回收核验_30主题与T14待本人确认.xlsx',data_only=False)
check(len(sheetrows(wb.worksheets[0]))==30 and len(sheetrows(wb.worksheets[1]))==8,'review workbook row roundtrip')
check(all(not r['human_member_review_date'] for r in rm),'no invented human review dates')
check(all(r['review_source_dependency_id']=='USER_REVIEW_V2_'+source_sha[:16] for r in rt),'current review source distinct from prior reference')
check(all(not cell.data_type=='f' for sheet in wb for row in sheet for cell in row),'export contains no formulas')
after=guard.check();check(after['status']=='PASS' and before['actual_sha256']==after['actual_sha256'],'1294frozen file hashes preserved')
dump(BASE/'protection_after.json',after)
current_previous_hashes={str(p.relative_to(PREV)):sha(p) for p in PREV.rglob('*') if p.is_file()}
check(current_previous_hashes==previous_hashes,'prior interface all files unchanged')
dump(BASE/'validation.json',{'status':'PASS','checks':checks,'protected_frozen_files':after['checked_files'],'prior_interface_files':len(previous_hashes),'source_fields_unmodified':True,'test250_content_read':False})
text=f'''# topics_v3补充审阅回收核验

已导入用户新回传表，原文件按字节保存在sources/。本次只新增审阅版本，不重新生成旧接口、不改模型或页面，也不读取独立250句测试正文/答案。

## 实际完成情况

- 30项主题的决定、审核人和意见全部有值：15同意、15需修改。原先14项空白意见已补齐，T14簇级意见由“不确定”改为“需修改”。
- 其中15项（LDA10+主BER4+辅助T14）的审核人仍为“本人（待确认）”，状态明确pending_personal_signoff；按原文保留为“内容完成、本人签核待确认”。另15项沿用上轮用户回传的自填“本人”，不是新增独立双人签核。
- T14全部8段已有意见：5同意、2需修改、1不确定。全部8段审核人仍为“本人（待确认）”，没有人工日期；不代填最终签核。
- D0234-01仍不确定，表示口味/价格/杯型解释边界未定，不更改历史has_need或主题分配。
- D0373-01明确否定腹泻，D0342-01为风味及睡眠主观经历，T14仍不构成统一肠胃或医疗主题。新意见建议称“甜度、风味与饮后主观体验混杂”，只另存未应用语义建议。
- 15项需修改均已提取为新语义修订提案；不对冻结模型命名/成员或26正式分类执行修改。
- 原18逐句证据表及C/B/E来源数据未改；未完成事项表只更新了审阅理由和后续动作，回传原值已另存。旧27项待办另作对照：原意见缺失已补齐，签核待确认/语义提案未应用/组员版本依赖仍需处理。

## 来源与追溯

单元格差异共{len(changes)}项，允许变化仅为主题/成员审阅字段与待办理由/动作，其他来源/原句/主题ID/关键词/全文未变化。完整差异review/cell_changes.csv。当前审阅来源单独写入import_source_sha256和USER_REVIEW_V2依赖ID，旧来源ID保留为prior_review_source_dependency_id；received_at是导入时间，不是人工审核日期。

## 验证

独立回读CSV及Excel，逐行核对30项主题、8段成员、15项待确认、T14不确定、来源原文/全文、签核空日期；{len(checks)}组检查通过。{after['checked_files']}个冻结保护文件和上版接口{len(previous_hashes)}个文件前后SHA256不变。未训练模型、未重算分类/主题分数、未选择B正式版本、未正式合并桌面项目。

## 下一步

1. 用户确认15项主题及T14的8段“本人（待确认）”内容是否为本人最终审核意见；如需修改，只改相应意见。D0234不确定可以保留，不要求硬判。
2. 确认后可在独立语义说明层应用审定的名称/范围，不改冻结聚类和原26分类。
3. B正式情感版本、A统一文档入口、C算法/审核范围和E事件映射仍按上版待确认清单推进。原18证据逐句状态仍不能自动签核。

打开review/审阅回收核验_30主题与T14待本人确认.xlsx查看当前状态；输入原表也可继续修订后回传。无需重新填写已经完成的长篇意见。
'''
(BASE/'reports/补充审阅核验报告.md').write_text(text,encoding='utf-8')
entry=f'''

## 48. 2026-12-14 topics_v3补充审阅回收v2（内容补齐，待本人最终签核）

- 用户回传Downloads/跨模块衔接_topics_v3_T14与其余14主题_审阅意见已补齐.xlsx。新独立目录modules/needs/integration/20261214_review_followup_v2，来源按字节副本、单元格差异、30主题overlay/15语义提案/T14八成员意见及新待办另存，不改上版接口或冻结模型/805/26类/页面，不读取独立250。
- 30主题内容均有决定/人/意见：15同意15需改。原空白14项及T14（15项）审核人仍“本人（待确认）”，normalized状态明示pending_personal_signoff，按内容完成/本人签核待确认保留；另15项沿用之前自填本人。不能因文件名已补齐就代签最终确认。
- T14成员5同意2需改1不确定，8项均本人待确认、日期空；D0234-01仍不确定。簇级T14改需修改，建议甜度/风味/饮后主观体验混杂；D0373万幸没腹泻否定保留，不造肠胃医学主题。全部原句及A/历史全文未改，不变历史gold或簇分配。
- 差异{len(changes)}单元格，仅审阅与待办描述字段；原18证据表及其他来源数据未改，原18仍pending。15项语义提案不应用到冻结结果；旧27待办有对照状态，新清单区分内容完成和签核待确认。review/审阅回收核验_30主题与T14待本人确认.xlsx供查看，不要求重填长评语。
- 独立CSV/Excel回读与保护共{len(checks)}组PASS；1294冻结文件及原接口{len(previous_hashes)}文件前后hash一致。现阶段下一步需用户本人明确确认15主题和8成员待确认意见；D0234不确定可保留。跨组A/B/C/E版本依赖未被本回传解决。
'''
handoff=ROOT/'PROJECT_CONTEXT_FOR_CODEX.md'
if '## 48. 2026-12-14 topics_v3补充审阅回收v2' not in handoff.read_text(encoding='utf-8'):
 with handoff.open('a',encoding='utf-8') as f:f.write(entry)
dump(BASE/'COMPLETE.json',{'status':'REVIEW_CONTENT_IMPORTED_PENDING_PERSONAL_SIGNOFF','summary':summary,'validation':'PASS','frozen_protected_files':after['checked_files'],'parent_interface_files_unchanged':len(previous_hashes),'handoff_sha256':sha(handoff)})
manifest={str(p.relative_to(BASE)):sha(p) for p in BASE.rglob('*') if p.is_file() and p.name not in ['artifact_sha256.json','run.log']}
dump(BASE/'artifact_sha256.json',manifest)
print(json.dumps(summary,ensure_ascii=False,indent=2));print('checks',len(checks),'parent unchanged',len(previous_hashes))
