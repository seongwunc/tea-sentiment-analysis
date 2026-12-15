from pathlib import Path
import json,hashlib,datetime
BASE=Path(__file__).resolve().parent;ROOT=BASE.parents[3]
def load(p):return json.loads(p.read_text(encoding='utf-8'))
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 return h.hexdigest()
v=load(BASE/'validation.json');before=load(BASE/'protection_before.json');after=load(BASE/'protection_after.json');q=load(BASE/'reports/matching_quality.json');catalog=load(BASE/'data/table_catalog.json');deps=load(BASE/'data/source_dependencies.json')
assert v['status']=='PASS' and before['status']==after['status']=='PASS' and before['actual_sha256']==after['actual_sha256']
assert len(catalog)==23 and len(deps)==51
report='''# D模块跨模块衔接准备完成报告

当前产物是独立接口草案和审计快照，存于modules/needs/integration/20261213_cross_module_v1。没有合并桌面React项目，没有改变805分类数据、四种分类模型、topics_v2、topics_v3或原26主题，没有读取独立250测试正文/答案，没有生成正式机会分数，也没有修改D展示。

**统一接口已准备**

以A的77,060行documents.csv为唯一文档权威底座，doc_id主键连接。本次导出310段需求及302来源文档，所有来源均存在且元数据逐字段保留。明确区分doc_primary_brand、opinion_brand、need_involved_brands_json；需求涉及品牌尚未标注，因此空数组，不从A/C复制。日期和缺失品牌原样保存，无固定回退。

共23张数据/关系表，289字段映射，51个文件级依赖；主外键、粒度、空值、版本及禁止输出写在interface_contract.json。原26主题和v3细分簇通过实际摘录共同成员建立经验对应表，该对应不等于语义等价或正式新增分类。

**实际关联结果**

| 项目 | 结果 | 限制 |
|---|---|---|
| A元数据 | 310段、302来源文档，全部匹配 | 仅使用A真实品牌/日期/品类等字段 |
| B双版本情感 | 各匹配302文档/310段；604文档版本行 | 93文档/96段对应文档情感不同；未选正式版，未生成句级gold |
| C观点 | 319行，覆盖173文档/175摘录 | 129文档/135摘录未匹配；同文档不等于同句需求指向 |
| C重复 | 228个唯一等价类，91行额外重复，72组含多行 | 原始行全部保留；后续聚合需明确等价组分母 |
| C摘录关系 | 321条摘录-观点关系；2行观点品牌不同于文档主品牌 | 角色分别保存，不强行统一品牌 |
| C明确比较句 | 直接匹配0 | 不能制造同句竞品对照 |
| E案例 | 同文档0；同讨论串2条关系/1个来源文档 | 同线程仅背景，不代表句中活动命中 |
| E品牌时间背景 | 47段/46文档产生47个候选 | 限样本内4事件、品牌相同且起始日前后7天；全部未确认活动提及 |
| 冻结主题分配 | 18组×310=5580行 | 只读取既有分配，不加载或重训模型 |

需求摘录与来源文档不是同一个统计单位。302文档中6个有多段需求，最多4段；C中95个匹配文档有多行观点，最多8行。若直接左连接C，310段会变456行，再连B/E还会扩大。因此接口分开保存实体和关系，未来UI使用嵌套数组，不将展开行数当需求数。

**人工表已接收并审计**

用户回传topics_v3_16个细粒度主题.xlsx已按字节保存来源副本。与冻结原始表比较78个单元格变化，均属于人工签核相关字段，正文/主题ID/关键词/代表句/原18证据/两项修订均未改变。

- 16个细粒度主题有实质填写：9同意、6需修改、1不确定（T14），审核人按用户自填“本人”保存。
- 10个LDA主题+4个主BER主题虽然状态写“已人工签核”，但决定、审核人和意见为空；保留原声明，另标明14项明细缺失，不伪造确认。
- 6项命名/解释修订已提取为未应用建议，不改冻结聚类或26正式主题。
- 原18证据逐句表仍pending，不从主题意见自动转为逐句签核。
- 不从文件时间或导入时间推断人工审核日期；缺失日期不会被伪填。

T14完整8段已另表和Excel提供：D0010-01、D0099-01、D0130-01、D0155-01、D0234-01、D0342-01、D0373-01、N0038。每段附未截断的存储摘录、A原始全文/清洗全文及历史来源全文。D0130-01的摘录原本含省略号，保留原样并另附完整上下文，不补写。D0373-01说“万幸没腹泻”，含否定；不能据关键词认定肠胃问题主题。T14仍保留原“不确定”，新逐成员决定保持空供用户确认。

**交付文件**

- reports/cross_module_field_mapping.csv：跨模块逐字段映射表。
- reports/匹配质量报告.md、matching_quality.json：匹配/缺失/重复/多对多及粒度说明。
- reports/数据版本依赖表.md、data_version_dependencies.csv：51个文件级版本依赖及SHA256。
- reports/待其他组员确认事项.md、pending_items.csv：B正式版本、A统一底座、C抽取与评测、E事件范围，以及D自身待办。
- reports/统一数据接口与整合方案.md、interface_contract.json：接口结构、主外键和整合条件。
- review/跨模块衔接_主题签核待办与T14完整8段.xlsx：30项原签核/规范化状态、T14全成员、6项建议、18证据和待办。
- data/：23张标准化CSV及表目录/依赖JSON；无正式机会评分字段。

**执行与验证**

依次使用已有.venv-topics/Scripts/python.exe运行protect.py before、build_interface.py、prepare_contract_reports.py、validate_interface.py、protect.py after、finalize_interface.py。没有安装新依赖或联网。validate_interface从磁盘独立回读原始来源及产物，1545项检查全部通过；包括T14全文Excel回读无截断、C完全重复等价类、E准确关系集合与时间窗口，以及空需求品牌/空句子情感gold。

1,294个冻结/保护文件前后哈希全部一致。数据准备初次运行曾将defaultdict空键计入C匹配文档，已修正为真实非空关系计数，独立校验特别从原始ID集合复算173匹配/129缺失，最终报告无该错误；这属于接口审计代码修正，没有模型或标签变更。

下一步优先复看T14完整8段并补14项签核明细，同时向B确认正式预测版本。现有D实验无需因此重新训练。后续语义overlay和看板整合另按确认口径进行，不自动变更冻结结果。
'''
(BASE/'reports/跨模块衔接准备完成报告.md').write_text(report,encoding='utf-8')
entry='''

## 47. 2026-12-13 跨模块统一接口v1、16主题回传导入及T14全成员复核材料

- 用户回传Downloads/topics_v3_16个细粒度主题.xlsx，授权继续准备接口/关联/质量报告，不正式合并桌面、不改冻结实验。新独立目录modules/needs/integration/20261213_cross_module_v1，主报告reports/跨模块衔接准备完成报告.md。来源副本原字节保留。23张CSV、289字段映射、51文件依赖、interface_contract及独立验证脚本；无机会分数、无页面变更、无重训/付费API，独立250正文答案不读。
- A唯一权威仍77060 documents.csv；导出302来源文档48原字段全部逐值一致，310摘录raw/model_text不变。文档主品牌doc_primary_brand、C观点品牌opinion_brand、需求涉及品牌need_involved_brands_json分开；需求品牌未标注保持[]，句级情感gold空。没有桌面13176拼凑记录、默认喜茶或固定日期回退。
- B output CSV+桌面experiment GZIP只并列审计，604文档版本行、310摘录×2上下文全部匹配；全文19725分类不同，D范围93文档/96摘录不同。未指定正式版本，也不把文档情感当需求句gold。
- C命中319观点行/173文档/175摘录，129文档/135摘录无观点，321摘录-观点关系。228完全重复等价类、91额外重复行、72组多行，全部原始行保留并另存等价组；2行观点品牌不同于A主品牌。全部319观点原句在A全文字面存在。C明确比较句同文档0。直接左连接C会把310扩456行，使用分表关系和distinct分母防计数膨胀。初始化defaultdict空键计数问题已修正并独立按ID集合复算173/129，不涉及模型/标签。
- E6事件（4样本内/2公开历史）、20案例：D同doc0；同A note_id不同doc有2关系/1需求文档。另47段/46文档满足同A主品牌且活动起始±7天，仅背景候选，未确认活动提及，非因果。所有关联理由和原始E理由分别保留。
- 回传表与冻结表78单元格变化，均签核字段。16细粒度主题均填决定/审核人本人/意见：9同意6需改1不确定T14；其余14（LDA10+主BER4）虽写已签核但决定/人/意见空，保留原状态并标明细不完整。原18逐句证据仍pending，不从主题审核自动转确认。6项命名建议提取为未应用overlay提案，不改冻结主题名或26正式类；审核日期缺失保持空，不推断。
- review/跨模块衔接_主题签核待办与T14完整8段.xlsx包含30项现状、T14全部8段及A原始/清洗全文和历史全文、6修改提案、18证据及待办。T14成员D0010/D0099/D0130/D0155/D0234/D0342/D0373均-01和N0038；D0373明确“万幸没腹泻”，不能依据关键词建医学主题，D0130历史摘录带省略号原样保存另附全文。不确定状态不代填。新逐成员判断全部留空。
- 18组冻结分配5580行全保留接口快照，所有topic key带corpus_version/trial/topic_id；另存26类-v3辅助簇按成员共现的交叉表，不宣称语义等价/新类。validate_interface从原源回读共1545检查PASS；保护清单1294文件前后hash一致（topics_v2/v3、681分类成果及16原页面数据）。更新交接仅本新记录。
- 下一步D复看T14完整8段、补14主题明细；A确认统一后端元数据/B统一正式标注模型预测评测hash/C补抽取审核评测和品牌口径/E补事件文档映射规则。完整待办27项在reports/pending_items.csv；接口与候选背景不等于正式合并或独立测试完成。
'''
p=ROOT/'PROJECT_CONTEXT_FOR_CODEX.md';text=p.read_text(encoding='utf-8')
if '## 47. 2026-12-13 跨模块统一接口v1' not in text:
 with p.open('a',encoding='utf-8') as f:f.write(entry)
summary={'status':'INTERFACE_DRAFT_VALIDATED_NOT_FORMAL_MERGE','quality':q,'source_dependencies':len(deps),'data_tables':len(catalog),'mapped_fields':289,'validation_checks_passed':v['checks'],'protected_files_unchanged':after['checked_files'],'handoff_sha256':sha(p),'completed_at':datetime.datetime.now().astimezone().isoformat()}
(BASE/'build_summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
(BASE/'COMPLETE.json').write_text(json.dumps({k:v for k,v in summary.items() if k!='quality'},ensure_ascii=False,indent=2),encoding='utf-8')
readme='''# D跨模块接口准备v1

从reports/跨模块衔接准备完成报告.md开始。这里只是可追溯的接口草稿和审计，不供正式机会排名/前端直接替换。

人工下一步打开review/跨模块衔接_主题签核待办与T14完整8段.xlsx。原始用户回传文件在sources/，不要覆盖；后续回传在新版本导入。

机器入口interface_contract.json；字段表reports/cross_module_field_mapping.csv；质量reports/matching_quality.json；完整51依赖data/source_dependencies.json。重新核验可运行：

```powershell
& '.venv-topics/Scripts/python.exe' -X utf8 modules/needs/integration/20261213_cross_module_v1/validate_interface.py
```

已完成目录不再原地重建，新增数据/签核时另建v2。protect.py读取既有冻结hash清单进行保护验证；不访问独立测试内容。不运行模型或API。
'''
(BASE/'README.md').write_text(readme,encoding='utf-8')
manifest={str(p.relative_to(BASE)):sha(p) for p in BASE.rglob('*') if p.is_file() and p.name not in ['artifact_sha256.json','finalize.log']}
(BASE/'artifact_sha256.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in summary.items() if k!='quality'},ensure_ascii=False,indent=2));print('Manifest files',len(manifest))
