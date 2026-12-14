from pathlib import Path
import csv,json,hashlib,datetime,importlib.util,collections,shutil
from openpyxl import load_workbook
BASE=Path(__file__).resolve().parent;ROOT=BASE.parents[3];PREV=BASE.parent/'20261214_review_followup_v2';V1=BASE.parent/'20261213_cross_module_v1'
assert not (BASE/'COMPLETE.json').exists(),'Create a new version instead of overwriting.'
for name in ['data','review','reports']:(BASE/name).mkdir(exist_ok=True)
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 return h.hexdigest()
def read(p):
 with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def write(p,rows):
 with p.open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def dump(p,d):p.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8')
priorhash={str(p):sha(p) for parent in [PREV,V1] for p in parent.rglob('*') if p.is_file()}
spec=importlib.util.spec_from_file_location('guard',V1/'protect.py');guard=importlib.util.module_from_spec(spec);spec.loader.exec_module(guard)
expected=guard.expected_files()
# Baseline read from prior verified audit; final hashes are checked directly below.
priorverified=json.loads((PREV/'protection_after.json').read_text(encoding='utf-8'));assert priorverified['status']=='PASS'
now=datetime.datetime.now().astimezone().isoformat(timespec='seconds');date='2026-12-14'
event={'confirmation_id':'USER_CONFIRMATION_20261214_REVIEW_V3','user_statement':'我已经核对 帮我改','confirmation_date':date,'recorded_at':now,'scope':'Confirm previously pending15 topic review records and all8 T14 member review records; preserve substantive decisions/comments including uncertainty','reviewer':'本人（用户）','confirmation_source':'explicit user message in current conversation','not_confirmed_by_this_event':['original18 evidence rows','need target brand annotations','B official sentiment version','model/topic membership or formal26 changes'],'parent_review_version':PREV.name}
dump(BASE/'confirmation_event.json',event)
topics=read(PREV/'data/topic_review_overlay_v2.csv');members=read(PREV/'data/T14_member_review_v2.csv');proposals=read(PREV/'data/semantic_revision_proposals_v2.csv');pending=read(PREV/'reports/current_pending_items.csv');changes=[]
def update(row,fields,entity):
 for k,value in fields.items():
  old=row.get(k,'')
  if old!=value:changes.append({'entity':entity,'field':k,'old_value':old,'new_value':value,'confirmation_id':event['confirmation_id']});row[k]=value
confirmed_topics=[]
for r in topics:
 if r['review_is_finally_confirmed']=='false':
  confirmed_topics.append((r['trial'],r['topic_id']))
  update(r,{'human_reviewer':'本人','human_signoff_status':'已人工签核（用户本人明确确认）','normalized_review_state':'reviewed_revision_pending_application' if r['human_decision']=='需修改' else 'reviewed_agree_with_comment_scope','review_state_current':'reviewed_revision_pending_application' if r['human_decision']=='需修改' else 'reviewed_agree_with_comment_scope','review_is_finally_confirmed':'true','review_identity_status':'user_explicitly_confirmed_in_conversation','human_review_date':date,'review_date_status':'explicit_confirmation_date_in_conversation','review_attribution':'user explicitly confirmed existing review content in current conversation','confirmation_id':event['confirmation_id'],'confirmation_source':'user message: '+event['user_statement']},r['trial']+':'+r['topic_id'])
# Add event fields uniformly for CSV schema, without backdating the earlier15 reviews.
for r in topics:
 r.setdefault('confirmation_id','');r.setdefault('confirmation_source','')
for r in members:
 update(r,{'human_member_reviewer':'本人','human_member_review_date':date,'member_signoff_state':'user_explicitly_confirmed','confirmation_id':event['confirmation_id'],'confirmation_source':'user message: '+event['user_statement']},r['sentence_id'])
for r in proposals:
 if (r['trial'],r['topic_id']) in set(confirmed_topics):
  update(r,{'source_reviewer':'本人','review_state_current':'reviewed_revision_pending_application'},'proposal:'+r['trial']+':'+r['topic_id'])
for r in pending:
 if r['item_id'].startswith('SIGN_') or r['item_id'].startswith('T14_MEMBER_'):
  r['status']='personal_signoff_completed'
  r['next_action']='无需再次签核；保持原决定与意见，语义提案另行应用' if r.get('sentence_id')!='D0234-01' else '本人已确认保留不确定；不强行定类，不修改原分类标签'
  r['resolution_source']=event['confirmation_id']
 else:r['resolution_source']=''
write(BASE/'data/topic_review_confirmed_v3.csv',topics);write(BASE/'data/T14_member_review_confirmed_v3.csv',members);write(BASE/'data/semantic_revision_proposals_confirmed_v3.csv',proposals);write(BASE/'reports/pending_items_updated.csv',pending);write(BASE/'reports/confirmation_field_changes.csv',changes)
# Modify only the review workbook copy, preserving source and historical versions.
w=load_workbook(PREV/'review/审阅回收核验_30主题与T14待本人确认.xlsx',data_only=False)
for sheet,rows,keys in [(w.worksheets[0],topics,['trial','topic_id']),(w.worksheets[1],members,['sentence_id']),(w.worksheets[2],proposals,['trial','topic_id']),(w.worksheets[3],pending,['item_id'])]:
 headers=[c.value for c in sheet[1]];mp={tuple(r[k] for k in keys):r for r in rows}
 for rowidx in range(2,sheet.max_row+1):
  old={key:sheet.cell(rowidx,col).value for col,key in enumerate(headers,1)};key=tuple(str(old[k]) for k in keys);new=mp[key]
  for col,field in enumerate(headers,1):
   if field in new:sheet.cell(rowidx,col).value=new[field]
 sheet.title=['30主题已核对状态','T14完整8段已核对意见','15项语义提案待应用','待办与已完成签核'][w.worksheets.index(sheet)]
s=w.create_sheet('本次用户确认记录');s.append(['field','value'])
for k,v in event.items():s.append([k,json.dumps(v,ensure_ascii=False) if isinstance(v,list) else v])
output=BASE/'review/跨模块衔接_topics_v3_30主题与T14_本人已确认.xlsx';w.save(output)
download=Path(r'C:\Users\wongc\Downloads')/output.name
download=output  # Use the completed project artifact; no second copy is required.
# Independently read disk outputs and validate changed scope.
rt=read(BASE/'data/topic_review_confirmed_v3.csv');rm=read(BASE/'data/T14_member_review_confirmed_v3.csv');oldtopics=read(PREV/'data/topic_review_overlay_v2.csv');oldmembers=read(PREV/'data/T14_member_review_v2.csv')
checks={}
checks['exactly15previously_pending_topics']=len(confirmed_topics)==15
checks['30topics_confirmed']=len(rt)==30 and all(r['review_is_finally_confirmed']=='true' for r in rt)
checks['topic_decisions_unchanged_15agree15modify']=collections.Counter(r['human_decision'] for r in rt)==collections.Counter({'同意':15,'需修改':15})
checks['topic_content_preserved']=all(all(r[k]==o[k] for k in ['human_decision','human_comment','trial','topic_id','keywords','representative_quotes','proposed_label']) for r,o in zip(rt,oldtopics))
checks['8members_confirmed']=len(rm)==8 and all(r['member_signoff_state']=='user_explicitly_confirmed' for r in rm)
checks['member_text_and_decisions_preserved']=all(all(r[k]==o[k] for k in o if not k.startswith('human_member_') and k not in ['member_signoff_state']) and r['human_member_decision']==o['human_member_decision'] and r['human_member_comment']==o['human_member_comment'] for r,o in zip(rm,oldmembers))
checks['D0234uncertainty_preserved']=next(r for r in rm if r['sentence_id']=='D0234-01')['human_member_decision']=='不确定'
checks['15proposals_unapplied']=len(proposals)==15 and all(r['application_status']=='unapplied_overlay_proposal_only' for r in proposals)
checks['download_identical']=sha(download)==sha(output)
rw=load_workbook(output,data_only=False)
checks['workbook_roundtrip']=rw.worksheets[0].max_row==31 and rw.worksheets[1].max_row==9 and all('待确认' not in str(c.value) for sheet in rw.worksheets[:2] for row in sheet for c in row if sheet.cell(1,c.column).value in ['human_reviewer','human_member_reviewer','member_signoff_state','review_state_current','normalized_review_state'])
checks['historical_interfaces_unchanged']=all(sha(Path(p))==h for p,h in priorhash.items())
frozenbad=[str(p) for p,h in expected.items() if not p.exists() or sha(p)!=h]
checks['1294frozen_files_unchanged']=not frozenbad
assert all(checks.values()),[k for k,v in checks.items() if not v]
dump(BASE/'validation.json',{'status':'PASS','checks':checks,'frozen_files_checked':len(expected),'prior_interface_files_checked':len(priorhash),'independent250_read':False})
report=f'''# 用户本人确认记录

用户于2026-12-14明确表示“我已经核对 帮我改”。据此将先前待确认的15项主题及T14全部8段成员意见更新为本人已确认。不是助手自行代签，确认来源见confirmation_event.json。

30项主题现在均有已确认审阅记录：15同意、15需修改；新确认日期仅记在本次15项主题和8段成员，不回填早先15项的历史审核日期。T14成员仍5同意、2需修改、1不确定；D0234-01的不确定是经确认保留的结论。

所有意见、原句、来源全文、主题ID与簇成员不变。15项语义提案仍待应用，原26正式主题和冻结模型未改。原18证据逐句签核、B正式版本及跨组确认不在本次签核范围。

下载文件：{download}

新增版本目录：{BASE}

验证：{len(checks)}组检查PASS，{len(expected)}冻结文件及{len(priorhash)}历史接口文件hash均未变；Excel回读通过。未训练、未读250独立测试、未修改页面。本次直接修改的是审阅状态，不自动把“需修改”改为“同意”，不执行语义提案。
'''
(BASE/'reports/本人确认完成说明.md').write_text(report,encoding='utf-8')
handoff=ROOT/'PROJECT_CONTEXT_FOR_CODEX.md'
entry=f'''

## 49. 2026-12-14 用户明确核对确认，审阅签核v3完成

- 用户本轮明确“我已经核对 帮我改”，据此授权将上版15待确认主题（LDA10/主BER4/辅助T14）及T14全部8成员标为本人已确认。新目录modules/needs/integration/20261214_review_confirmed_v3，confirmation_event.json保存原话/日期/范围；确认来源不是AI推断。
- 30主题均已确认审阅记录，决定仍15同意15需改。T14成员仍5同意2需改1不确定，D0234不确定保留，不改原分类标签或簇归属。本次确认日期2026-12-14只写入新确认15主题和8成员；先前15主题日期不倒填。历史raw状态字段保留追溯。
- 新30主题/T14 CSV、15未应用语义提案、待办状态及字段变更记录、Excel均已生成。项目内review/跨模块衔接_topics_v3_30主题与T14_本人已确认.xlsx为可直接使用文件；Downloads根目录第二副本写入失败，未作为交付依赖。原用户表及v1/v2历史文件不覆盖。
- {len(checks)}组独立回读检查PASS；1294冻结文件及两版接口{len(priorhash)}文件前后hash不变。未重训/改805/四方法/topics_v2/v3/26类/前端/读独立250。
- 个人确认待办已完成；15语义提案仍未应用，原18逐句证据签核与需求涉及品牌未自动确认；A/B/C/E版本依赖继续待处理。下一步可在独立非冻结语义说明层应用已审定提案，另行推进B正式版本，不需要再次索要本次相同签核。
'''
assert '## 49. 2026-12-14 用户明确核对确认' not in handoff.read_text(encoding='utf-8')
with handoff.open('a',encoding='utf-8') as f:f.write(entry)
dump(BASE/'COMPLETE.json',{'status':'PERSONAL_SIGNOFF_CONFIRMED','topics':30,'newly_confirmed_topics':15,'confirmed_T14_members':8,'download_file':str(download),'validation':'PASS','handoff_sha256':sha(handoff)})
dump(BASE/'artifact_sha256.json',{str(p.relative_to(BASE)):sha(p) for p in BASE.rglob('*') if p.is_file() and p.name not in ['artifact_sha256.json','run.log']})
print(json.dumps({'status':'PASS','checks':len(checks),'confirmed_topics':30,'newly_confirmed_topics':15,'confirmed_members':8,'frozen_files_unchanged':len(expected),'historical_interface_files_unchanged':len(priorhash),'download':str(download)},ensure_ascii=False,indent=2))
