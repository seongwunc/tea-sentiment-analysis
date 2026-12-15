"""New v3 qualitative review, visuals and version report; final human fields blank."""
import os
os.environ['MPLCONFIGDIR']=str(__import__('pathlib').Path(__file__).resolve().parent/'setup_logs_topics_v3/matplotlib_cache')
import json,csv,html,collections
import numpy as np
from pathlib import Path
from prepare_annotation import ROOT,read_csv,write_csv,sha
from run_topics_v3 import RUN,load,dump
OLD=RUN.parent/'20261213_topics_v2'
NAMES=['lda_k10_s42','bertopic_m25_s42_zh','bertopic_m8_s42_zh']
LDA=[('口味、旧品与饮后体验混杂','混杂','泛词好喝/一次与黑糖粉粿口味、睡眠体验、下架品项混合'),('配方浓淡、甜度与品控','部分明确','跨店配方差异及水味有证据，但并非所有句子同一诉求'),('分装容量、价格与旧品混合','混杂','分装设计/提醒问题较明确，茶杯价格和回归诉求并存'),('新旧风味和可可浓郁度','部分明确','茶味淡、可可不浓有证据，混入其他品项变化'),('异味、甜度与饮后体验混杂','混杂','怪味与七分偏甜、心慌睡眠等不能合为同一需求'),('寡淡、价格与新品体验混杂','混杂','水味与贵/下架等多方向，不能全部视作浓度诉求'),('产品品项、温度与价格混杂','混杂','只能冰饮、茶味过浓与价格问题不同，产品名不是需求'),('总体口味、质地与宣传体验','混杂','异味、宣传实物差异和配料口感等多方向'),('旧品变化、优惠和泛差评','混杂','优惠减少与复刻味道变化及一般难喝混合'),('重复购买叙事与多项体验','混杂','一次/两次及复合多条目，含料量/质地/饮后反馈，不是统一主题')]
COARSE=[('甜度、冰量与风味体验混合','部分明确','83段包含加糖/甜度、质地与冰温诉求，不能单一命名'),('泛差评与购买叙事混合','混杂','70段以好喝/第一次等泛词聚集，兼有旧品与口感'),('价格、包装、宣传与品控混合','混杂','50段有具体需求证据，但跨多个方向'),('产品品项、旧品与风味混合','混杂','28段柠檬葡萄可可等产品词及下架/配料诉求并存')]
FINE=[('价格优惠、包装及购买体验混合','部分明确','优惠/加料价格有证据，但分装/宣传及旧品等混入，50段不全为价格'),('寡淡与泛负面评价混合','部分明确','白开水/速溶少等提示浓淡，也有大量泛差评'),('旧品下架与回归诉求','较明确','明确何时回归有证据；状态陈述需上下文，不能全算期望'),('甜度档位与相反甜度诉求','部分明确','不加糖仍甜、三分齁甜与三分寡淡并存，分析需拆方向'),('产品名、配料与旧品混合','混杂','波波/伯牙等品项与旧品期待交错，未形成单一需求'),('泛差评、风味与系列品项','混杂','叙述用语和产品名为主，不应自动生成新品机会'),('碎渣、糊嘴等饮品质地','较明确','碎沫喇嗓子、麻薯渣、涩油糊嘴有真实不同来源'),('晚间饮用与睡眠/心慌体验','较明确','多条直接自述时间与失眠；部分存在不确定因果，不能医学外推'),('冰量、冰温与饮用配套','部分明确','少冰仍多有2条证据，温热选择与缺勺子需分别解释'),('首次/多次购买叙事','混杂','第一次第二次主要是叙事线索，不是统一需求'),('水果配料分量与质地体验','部分明确','芒果果肉少酸、糯米量与冰沙变化并存，不能单一配方归因'),('水果品项、旧配方与回归','混杂','棒打鲜橙等品名混合甜度、配方改变和下架'),('异味与怪味主观体验','较明确','怪味/臭味多来源证据仍在；不是变质或食品安全鉴定'),('偏甜及糖度调整体验','较明确','巴斯克/鲜牛乳/调糖仍甜有直接证据，个体口感差异保留'),('泛风味与饮后感受混杂','混杂','腹泻只是top词之一，8段还含无味和偏甜，不可命名为可靠腹泻主题'),('产品品项与口味/下架混合','混杂','柠檬/葡萄/可可等产品词主导，不是统一需求')]
def create_review():
 rows=[];align=read_csv(RUN/'comparison/topic_correspondence_all18.csv')
 for name,notes in zip(NAMES,[LDA,COARSE,FINE]):
  reps=read_csv(RUN/'trials'/name/'representatives.csv');members=read_csv(RUN/'trials'/name/'assignments.csv')
  for t in read_csv(RUN/'trials'/name/'topics.csv'):
   tid=int(t['topic_id']);label,clarity,note=notes[tid];rs=[r for r in reps if int(r['topic_id'])==tid]
   mapping=[r for r in align if r['v3_trial']==name and r['v3_topic']==str(tid)]
   rows.append({'corpus_version':'topics_v3','trial':name,'topic_id':tid,'assigned_texts':t['assigned_texts'],'proposed_label':label,'assistant_semantic_clarity':clarity,'assistant_note':note,'keywords':t['keywords'],'representative_ids':' | '.join(r['sentence_id'] for r in rs),'representative_quotes':'\n'.join(r['sentence_id']+': '+r['raw_excerpt'] for r in rs),'v2_overlap_topic_candidates':' | '.join(r['v2_topic']+f" (Jaccard={float(r['membership_jaccard']):.3f})" for r in mapping),'v2_review_transferred':'NO','review_provenance':'AI assistant qualitative source review; not final human signoff','human_signoff_status':'待人工签核（v3新主题）','human_decision':'','human_reviewer':'','human_comment':''})
 write_csv(RUN/'review/topics_v3_new_semantic_review.csv',list(rows[0]),rows)
 from openpyxl import Workbook
 from openpyxl.styles import Font,PatternFill,Alignment
 from openpyxl.worksheet.datavalidation import DataValidation
 wb=Workbook();wb.remove(wb.active)
 tables=[('v3主题待签核30项',rows),('原18证据在v3位置',read_csv(RUN/'comparison/prior18_evidence_v3_locations.csv')),('两项已批准修订',read_csv(RUN/'data/revision_log.csv'))]
 for title,rs in tables:
  ws=wb.create_sheet(title);ws.append(list(rs[0]))
  for r in rs:ws.append([r[k] for k in rs[0]])
  ws.freeze_panes='D2';ws.auto_filter.ref=ws.dimensions
  for c in ws[1]:c.font=Font(color='FFFFFF',bold=True);c.fill=PatternFill('solid',fgColor='244563')
  for col in ws.columns:
   ws.column_dimensions[col[0].column_letter].width=25
   for c in col[1:]:c.alignment=Alignment(wrap_text=True,vertical='top')
  for key in ['assistant_note','representative_quotes','raw_excerpt','caution']:
   if key in rs[0]:ws.column_dimensions[ws.cell(1,list(rs[0]).index(key)+1).column_letter].width=65
  for n in range(2,ws.max_row+1):ws.row_dimensions[n].height=85
  if title=='v3主题待签核30项':
   ix=list(rs[0]).index('human_decision')+1;letter=ws.cell(1,ix).column_letter;dv=DataValidation(type='list',formula1='"同意,需修改,不确定"');ws.add_data_validation(dv);dv.add(f'{letter}2:{letter}{ws.max_row}')
   for key in ['human_decision','human_reviewer','human_comment']:
    col=list(rs[0]).index(key)+1
    for n in range(2,ws.max_row+1):ws.cell(n,col).fill=PatternFill('solid',fgColor='FFF2CC')
 wb.save(RUN/'review/topics_v3_新主题与原句对应_待人工签核.xlsx')
 return rows

def figures(rows):
 import matplotlib
 matplotlib.use('Agg')
 import matplotlib.pyplot as plt
 from matplotlib.font_manager import FontProperties
 plt.rcParams['font.family']=FontProperties(fname='C:/Windows/Fonts/msyh.ttc').get_name();plt.rcParams['axes.unicode_minus']=False
 comparison=read_csv(RUN/'comparison/all18_configuration_metric_deltas.csv');fig,axes=plt.subplots(2,2,figsize=(15,10))
 for method,marker in [('lda','o'),('bertopic','s')]:
  ms=[r for r in comparison if r['method']==method]
  for ver,color in [('v2','#777777'),('v3','#26807C')]:axes[0,0].scatter([int(r[f'{ver}_topics']) for r in ms],[float(r[f'{ver}_c_npmi_own_reference']) for r in ms],label=method+' '+ver,color=color,marker=marker,alpha=.8)
 axes[0,0].set(xlabel='实际主题数',ylabel='各自语料滑窗c_npmi',title='18配置：不同语料，不能当模型能力增益');axes[0,0].legend(fontsize=8)
 seed42=[r for r in comparison if r['seed']=='42'];x=np.arange(len(seed42));labels=[r['trial'].replace('_s42_zh','').replace('_s42','') for r in seed42]
 axes[0,1].bar(x-.18,[float(r['v2_c_npmi_own_reference']) for r in seed42],.36,label='v2');axes[0,1].bar(x+.18,[float(r['v3_c_npmi_own_reference']) for r in seed42],.36,label='v3');axes[0,1].set_xticks(x,labels,rotation=25);axes[0,1].set(title='seed42各配置（全部保留）',ylabel='各自语料c_npmi');axes[0,1].legend()
 for name,color in [('bertopic_m25_s42_zh','#C97A3A'),('bertopic_m8_s42_zh','#26807C')]:
  a=read_csv(RUN/'trials'/name/'assignments.csv');counts=collections.Counter(int(r['topic_id']) for r in a);keys=sorted(counts);axes[1,0].plot(keys,[counts[k] for k in keys],marker='o',label=name,color=color)
 axes[1,0].set(xlabel='主题ID（-1离群）',ylabel='文本数',title='v3主题分布');axes[1,0].legend(fontsize=8)
 oldst=load(OLD/'stability.json');newst=load(RUN/'stability.json');x=np.arange(6);labels=[r['method']+str(r['parameter_value']) for r in newst]
 axes[1,1].bar(x-.18,[r['keyword_jaccard_mean'] for r in oldst],.36,label='v2');axes[1,1].bar(x+.18,[r['keyword_jaccard_mean'] for r in newst],.36,label='v3');axes[1,1].set_xticks(x,labels,rotation=25);axes[1,1].set(title='跨种子关键词匹配稳定性',ylabel='平均Jaccard');axes[1,1].legend()
 fig.tight_layout();fig.savefig(RUN/'visualizations/v2_v3_comparison.png',dpi=180);fig.savefig(RUN/'visualizations/v2_v3_comparison.svg');plt.close(fig)
 for name in NAMES:
  rs=[r for r in rows if r['trial']==name];fig,ax=plt.subplots(figsize=(12,max(4,.43*len(rs))));ax.barh([f"T{r['topic_id']} {r['proposed_label']}" for r in rs],[int(r['assigned_texts']) for r in rs],color='#26807C');ax.invert_yaxis();ax.set(xlabel='分配摘录数，不含离群',title='topics_v3 '+name+'（暂定名称待人工签核）');fig.tight_layout();fig.savefig(RUN/'visualizations'/f'{name}_distribution.png',dpi=160);plt.close(fig)
 from sklearn.decomposition import PCA
 import plotly.graph_objects as go
 xy=PCA(n_components=2,svd_solver='full',random_state=42).fit_transform(np.load(RUN/'embeddings.npy'));corpus=read_csv(RUN/'data/corpus.csv');f=go.Figure();groups=[]
 for name in NAMES:
  a=read_csv(RUN/'trials'/name/'assignments.csv');indexes=[]
  for tid in sorted({int(r['topic_id']) for r in a}):
   ii=[i for i,r in enumerate(a) if int(r['topic_id'])==tid];indexes.append(len(f.data));label=next((r['proposed_label'] for r in rows if r['trial']==name and r['topic_id']==tid),'离群')
   f.add_trace(go.Scatter(x=xy[ii,0],y=xy[ii,1],mode='markers',marker={'size':7,'opacity':.75},name=f'T{tid} {label}',visible=name==NAMES[0],text=[html.escape(corpus[i]['sentence_id']+' | '+corpus[i]['brand_primary']+' | '+corpus[i]['raw_excerpt']) for i in ii],hovertemplate='%{text}<extra>%{fullData.name}</extra>'))
  groups.append(indexes)
 f.update_layout(title='topics_v3310段：PCA仅供浏览，不是聚类空间或质量评估',height=760,updatemenus=[{'buttons':[{'label':name,'method':'update','args':[{'visible':[i in ix for i in range(len(f.data))]}]} for name,ix in zip(NAMES,groups)],'x':0,'y':1.15}])
 table='<table><tr><th>配置/主题</th><th>暂定名称</th><th>关键词</th><th>审阅说明及代表原句</th></tr>'
 for r in rows:table+='<tr>'+''.join('<td>'+html.escape(str(v)).replace('\n','<br>')+'</td>' for v in [r['trial']+'/T'+str(r['topic_id']),r['proposed_label'],r['keywords'],r['assistant_note']+'\n'+r['representative_quotes']])+'</tr>'
 text='<!doctype html><meta charset="utf-8"><title>topics_v3独立实验浏览</title><style>body{font-family:Microsoft YaHei,sans-serif;margin:24px}table{border-collapse:collapse}td,th{border:1px solid #ccc;padding:8px;vertical-align:top}</style><h1>topics_v3：310段需求摘录</h1><p>D0216仅在v3排除；N0091只补]。本页独立于D系统页面，所有名称为AI辅助定性建议、尚待人工签核。v2的33项意见未迁移为v3签核。</p>'+f.to_html(full_html=False,include_plotlyjs=True)+table+'</table>'
 (RUN/'visualizations/topics_v3_主题交互浏览.html').write_text(text,encoding='utf-8')

def report(rows):
 comp=load(RUN/'comparison/version_comparison.json');metrics=read_csv(RUN/'comparison/all18_configuration_metric_deltas.csv');oldsel=load(OLD/'selection.json');sel=load(RUN/'selection.json');audit=load(RUN/'data_audit.json');p=load(RUN/'protocol.json');st=load(RUN/'stability.json');oldst=load(OLD/'stability.json');embed=load(RUN/'embedding_execution.json');ev=read_csv(RUN/'comparison/prior18_evidence_v3_locations.csv')
 text='''# D模块 topics_v3：LDA/BERTopic重跑与v2版本差异报告

## 1. 实际执行结论

已按用户明确修订决定完成topics_v3全部18组固定配置：LDA 9组、BERTopic 9组，模型、参数、分配、关键词、代表句及日志保存。全部310条句向量重新编码，没有复用v2缓存。独立重载/复算已通过。原26人工主题仍为系统正式口径，D页面/四种需求分类模型/805句数据未改，独立250正文答案未读取。

## 2. 数据修订与统计单位

原400段历史摘录和391来源文档作为历史快照全部保留。D0216-01只在v3排除，原因“不属于当前消费者产品、购买及服务体验需求范围”；旧痛点/服务改进标签和源文不改。N0091仅在原末尾[哭惹R后补一个]，其他正文不改。两项旧值、新值、来源doc_id/note_id、原因、原标签、审核状态和记录时间在data/revision_log.csv；审核状态仅表示用户本轮明确决定，不是为新主题代填签核。

实际重新预处理并验证：**310段、302来源文档、783词、323参考窗口**；排除90段=原89段不足2词+1段范围排除。原400段=310纳入+89短段排除+1范围排除。品牌分布喜茶51、蜜雪冰城69、霸王茶姬58、茉莉奶白61、一点点71。归一化精确/0.9近重复命中0；来源归一化对齐失败0，旧N0091对齐问题消除；封存预留组交集0（仅组ID，不打开测试内容）。

399是旧展示按(doc_id,type,topic)合并后的记录数，不是主题建模筛选分母。data/original400_to399_mapping.csv共400映射行、399历史组，逐组验证展示句连接关系。D0366-01与D0366-补01是同文档/同类型/同主题的两段不同摘录，旧展示用“ || ”合并，在v3仍分别建模。旧399展示快照完整保留，不重生成。不能把“311+89”或“310+90”解释成399，也不能把排除后399活动摘录与旧399展示条混为同一单位。

## 3. 固定协议与运行条件

完全沿用v2全部18配置/随机种子/选择规则。LDA sklearn batch，K6/10/14、max_iter40、默认先验1/K、n_jobs1；BERTopic min_cluster_size8/15/25，每配置seed42/2026/20261212，multilingual、UMAP n_neighbors15/n_components5/min_dist0/n_epochs200/metric cosine、HDBSCAN min_samples3/euclidean/eom、top10共享词表cTFIDF、不强制主题数、不回收离群。jieba HMM=False/品牌固定停用/中文词长>=2、min_df1/max_df.85不改。实际clean/分词后词袋规则、embed、trial、reference_windows、intrinsic函数与v2冻结代码AST对照一致，配置和评分规则一致；改动仅初始化语料来源、明确修订与新输出目录。

预训练sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2，revision e8f8c211226b894fcb81acc59f3b34ba3efd5f42（官方模型卡Apache-2.0），仍使用.venv-topics已锁定环境。句向量310×384、CUDA FP32、归一化、native128，无截断/分块。生成耗时2.732秒含加载，峰值GPU allocated540476928字节（约515.4MiB）。CPU负责LDA/UMAP/HDBSCAN。实际环境、依赖、硬件与权重引用/哈希留存，无付费API、电费及硬件摊销未测。

初次初始化在保存语料/协议后因辅助脚本缺BASE变量报NameError，尚未编码或拟合；修复变量后补齐代码/数据哈希快照，保留原失败日志及initialization_recovery.json，未改已生成语料或协议。18模型配置均一次有效训练，无失败模型被覆盖。

## 4. 原选择规则下的主选变化

仅以seed42配置按最大c_npmi、其次多样性、覆盖率和配置顺序选主模型；其他种子只用于稳定性。细粒度辅助仍固定min_cluster_size8 seed42，不将它冒充指标最优配置。

|版本/用途|配置|主题数|离群|c_npmi|多样性|
|---|---|---:|---|---:|---:|
'''
 for ver,folder,selection in [('v2',OLD,oldsel),('v3',RUN,sel)]:
  for role,name in [('LDA主选',selection['selected']['lda']),('BER主选',selection['selected']['bertopic']),('BER细粒度辅助','bertopic_m8_s42_zh')]:
   m=load(folder/'trials'/name/'metrics.json');text+=f"|{ver} {role}|{name}|{m['topic_count']}|{m['outlier_count']}/{m['n']}（{m['outlier_ratio']:.2%}）|{m['coherence_c_npmi']:.6f}|{m['topic_diversity']:.6f}|\n"
 text+='''
LDA主选从K14转K10；BER主选仍min25，但从3主题变4主题。v3主选BER的NPMI高于主选LDA，和v2的相对次序不同；所有分数仍负，原句审阅仍发现混杂。主选稳定性也没有同步全面提高，因此不能只看单分数换用系统口径。

## 5. 全18配置指标变化

c_npmi仍是top10关键词的45词对、滑窗20词、不共现=-1、不平滑、Pij=1约定1，主题内均值再主题间不加权均值，排除-1主题；不是c_v/准确率。多样性为top10唯一词数/词数。v2使用311段324窗口、v3使用310段323窗口，各自本语料无监督诊断。跨版本语料/词表/向量输入不同，下面差值不能直接解释为模型能力提升，也不是统计显著性结果。

|配置|主题数v2→v3|离群数v2→v3|NPMI v2|NPMI v3|差值|多样性v2→v3|
|---|---|---|---:|---:|---:|---|
'''
 for r in metrics:text+=f"|{r['trial']}|{r['v2_topics']}→{r['v3_topics']}|{r['v2_outliers']}→{r['v3_outliers']}|{float(r['v2_c_npmi_own_reference']):.6f}|{float(r['v3_c_npmi_own_reference']):.6f}|{float(r['delta_c_npmi_own_reference']):+.6f}|{float(r['v2_diversity']):.6f}→{float(r['v3_diversity']):.6f}|\n"
 text+='''
另保存共同参考语料诊断：在固定v3的310段/323窗口上，分别对v2、v3每配置关键词重算NPMI，列在all18_configuration_metric_deltas.csv的aux列。它只消除参考窗口不一致，不消除训练语料不同、主题数不同和选择偏差，不替换旧主成绩。

### 跨种子稳定性

同一配置三seed两两Hungarian关键词Jaccard（未匹配计0）和ARI。ARI分别报告全部文本（含-1）和两次共同非离群子集；共同样本数详见stability.json。粗细粒度影响稳定性，种子重复不是独立测试或抽样置信区间。

|配置|v3三seed主题数|关键词Jaccard v2→v3|全样本ARI v2→v3|共同非离群ARI v2→v3|
|---|---|---|---|---|
'''
 for a,b in zip(oldst,st):text+=f"|{b['method']}{b['parameter_value']}|{b['topic_counts']}|{a['keyword_jaccard_mean']:.6f}→{b['keyword_jaccard_mean']:.6f}|{a['ari_all_mean']:.6f}→{b['ari_all_mean']:.6f}|{a['ari_common_inliers_mean']:.6f}→{b['ari_common_inliers_mean']:.6f}|\n"
 text+='''
v3 BER min25虽然三个seed均4主题，关键词匹配稳定性约.436，低于v2约.697；不能只按主题数一致判稳定。细粒度min8的关键词稳定性约.410，较v2约.321高，但主题仍有混杂/离群。

### 运行成本

所有配置实际拟合保存时间/峰值进程RSS/模型字节数在各metrics.json。LDA单组约0.8–0.95秒；BER约19.5–20.4秒。注意原字段seconds_fit_save_excludes_import_and_evaluation在BER分支实际上包含方法导入和UMAP首次编译等，排除解释器启动与评价；不能把差值当纯算法算力比较。RSS含导入基线、50ms采样可能漏峰；embedding共享耗时单列一次，BER部署还需470.6MB句向量权重，不能仅按小pickle算成本。

## 6. D0216排除与N0091修复的影响

D0216只从v3建模中排除，旧400审计/原标签/来源文档仍在，805分类数据未动。它带入的5个独有词从共同词表移除，模型词数/文档数/顺序和参数随机初始化的维度发生变化；LDA重新拟合后其他文本分配会变，不是删除一条后简单保留旧概率。N0091词袋不变，因此本次LDA输入变化来自D0216排除和重新词表，而非表情修复；不能把LDA主题变化归因N0091表情。

N0091仅补]后clean移除完整表情，句向量输入改变。新旧向量余弦约.98343，非数值舍入噪声。本次两修订同时执行，BER没有额外训练“仅排除/仅修复”的因果消融，不能把全部聚类差异归因某一项；也没有为此擅自增加训练配置。

#### N0091同配置对应（数字是版本内ID，不自动表示语义改变）

|配置|v2主题|v3主题|是否在最大样本重叠对应簇|
|---|---:|---:|---|
'''
 for r in comp['N0091_details']:text+=f"|{r['trial']}|{r['v2_topic']}|{r['v3_topic']}|{'是' if r['remains_in_corresponding_cluster'] else '否／未匹配'}|\n"
 text+='''
seed42细粒度BER的N0091从T5→T6，但T5与T6为最大共同样本重叠对应的质地簇，原词“嘴里/口感”等仍在，不应称发现全新需求；主选BER T1→T0也属于对应簇。部分其他seed进入-1，显示小语料聚类不稳定。LDA主选配置本身K14→K10，不能拿两个版本的数字ID直接比。topic_correspondence_all18.csv给出共同310样本的Hungarian成员Jaccard和关键词Jaccard；all_nonzero_topic_overlaps.csv同时保留分裂/合并，避免强制一一匹配掩盖变化。

## 7. 原有细分线索是否仍存在

原18条证据原句全部保留、内容未改。以下是细粒度BER seed42中的位置，不是整簇人工标签：

|需求线索|证据ID|v2主题→v3主题|结论|
|---|---|---|---|
'''
 for name in dict.fromkeys(r['candidate'] for r in ev):
  rs=[r for r in ev if r['candidate']==name];trans='、'.join(dict.fromkeys('T'+r['v2_topic']+'→T'+r['v3_topic'] for r in rs));text+=f"|{name}|{', '.join(r['sentence_id'] for r in rs)}|{trans}|原句线索仍在，待v3主题人工审阅|\n"
 text+='''
异味、碎渣/糊嘴、减糖后仍甜、少冰执行、晚间睡眠体验、回归与价格线索仍有实际原句支撑。T7睡眠簇14段、T12异味9段、T6质地14段；不能把大小变化当市场发生率变化。缺勺子仍只有单例，不升级为新需求。新T14关键词有“腹泻”，但代表句/成员还含无味、偏甜等，不能据一个关键词制造“新肠胃主题”或医学因果。异味不证明变质，睡眠不作医学因果，减少甜度不证明实际含糖量。

未证实旧26类之外新的正式需求大类。总体主要线索未被推翻，但主题边界、簇规模、部分成员及主选模型发生变化；这要求新审阅，不能延用v2签核。

## 8. 审阅、应用与待确认事项

原33项主题审阅和回传预审均另存并显式标topics_v2，不迁移为v3人工决定。新建30项审阅（LDA主选10+BER主选4+BER辅助16），保存新关键词/代表句、AI辅助解释与v2自动匹配候选，human_decision/reviewer/comment全部留空。两条语料修订是用户已明确批准，主题含义/新品机会仍未人工签核，不能混同。

建议原26人工主题继续系统正式口径，v3细粒度BER16仅离线辅助发现/复核，LDA作课程对照。主选BER4仍过宽、泛词混杂，不能直接写入机会图。新需求机会仍须真实原句、正式B情感版本、竞品/供给证据和可行性审查；频率高不等于未满足。本轮不混B临时情感，不改D前端。

待人工：①审阅v3新30项名称/混杂边界，尤其甜度相反方向、价格与包装混簇；②确认离群中的重要小众需求，主选4主题未覆盖就不能视作无需求；③单例缺勺子/泛肠胃词继续留线索，不擅立新主题；④旧400人工确认范围/89短句排除偏差依然存在，不因本轮两项修复称全语料完成独立人工金标。之后再与B/C负责人确认版本/ID、审核机会图证据；独立250依然封存，本轮未使用。

## 9. 文件与验证

- data/：原400快照、399展示快照及逐条映射、391源文保留、新310语料/分词/783词表/计数矩阵、90排除及2修订日志。
- embeddings.npy / embedding_execution.json：全新310×384向量及模型revision/token审计。
- trials/：全部18模型、参数、分配、关键词、代表句、指标、完成标记和模型hash；失败日志不覆盖。
- comparison/：全18指标变化/附加共同参考NPMI、共同310样本逐条配对、主题重叠/匹配、新旧N0091向量/分配及原18证据位置。
- review/：v2原33及回传预审显式版本标记；v3新30主题待签核Excel/CSV，无代填人工决定。
- visualizations/：版本比较PNG/SVG、主题分布PNG、自包含交互HTML；均独立实验文件，不是D前端改动。
- code/、logs/、protocol.json、requirements.lock.txt、独立verification与最终manifest：复现和保护证据。

verify_topics_v3_models.py独立扫描323窗口复算18模型NPMI/多样性/离群比、独立ARI计数与关键词Hungarian复算全部seed配对；9LDA重载transform重现完整310概率/标签，9BER重载验证topics_/关键词/cTFIDF/UMAP坐标/词表；不把近似预测当重新拟合复现。数据修订、映射、父版本/805分类哈希、环境锁等再由最终验证核验。重跑入口run_topics_v3.py init/embed/trial，已有run的不可覆盖保护保持；需要再次实验必须新版本，不能删除本run重做。
'''
 (RUN/'D模块_topics_v3与v2主题实验版本差异报告.md').write_text(text,encoding='utf-8')
 (RUN/'README.md').write_text('# topics_v3：用户批准的两项语料修订与18组固定重跑\n\n请先读D模块_topics_v3与v2主题实验版本差异报告.md。310摘录/302文档/783词/323窗口；历史400与399展示映射留存。LDA主选K10、BER主选min25四主题、辅助min8十六主题。语料修订已批准，新主题30项待人工签核。原26类/页面/805数据/独立250不改不读。\n\n模型和逐条结果在trials，版本对照在comparison，新审阅Excel在review，独立HTML在visualizations。全部18配置保留，跨版本指标不作模型能力提升解释。\n',encoding='utf-8')
 dump(RUN/'review/qualitative_review_summary.json',{'review_provenance':'AI assistant qualitative source reading; human decision fields blank','corpus_version':'topics_v3','new_review_count':len(rows),'prior_v2_reviews':33,'by_trial':{name:dict(collections.Counter(r['assistant_semantic_clarity'] for r in rows if r['trial']==name)) for name in NAMES},'not_human_accuracy':True,'user_approved_corpus_patches':2,'evidence_quotes_retained':18})
 print('V3_REPORT_REVIEW_VISUALS',len(rows))
def main():
 rows=read_csv(RUN/'review/topics_v3_new_semantic_review.csv') if (RUN/'review/topics_v3_new_semantic_review.csv').exists() else create_review()
 for r in rows:r['topic_id']=int(r['topic_id'])
 figures(rows);report(rows)
if __name__=='__main__':main()
