"""Evidence review and standalone figures/reports; never updates the application."""
import os
os.environ['HF_HUB_OFFLINE']='1';os.environ['TRANSFORMERS_OFFLINE']='1'
import csv,json,html,collections,shutil,sys
from pathlib import Path
from prepare_annotation import ROOT,read_csv,write_csv,sha
BASE=ROOT/'modules/needs/experiments';RUN=BASE/'runs/20261213_topics_v2'
def load(p):return json.loads(p.read_text(encoding='utf-8'))
def dump(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
SELECT=['lda_k14_s42','bertopic_m25_s42_zh','bertopic_m8_s42_zh']
LDA=[('口味体验与旧品交错','混杂','泛词一次/好喝与新品异味、旧品复刻混合'),('价格与口味交错','混杂','价格优惠代表句与芋泥异味同簇'),('水果/茶底名称交错','混杂','伯牙奶茶配比与心慌睡眠诉求同簇'),('寡淡/甜腻与配料体验','混杂','去芝士调味乳与标准甜度口味混合'),('新旧产品风味对比','混杂','芒果料量/融化与可可浓郁度混合'),('甜度与异味','部分明确','不加糖仍齁甜有证据，但混入怪味'),('草莓麻薯与旧品/服务','混杂','壳不能单卖与太甜口干同簇'),('口味浓淡与配方','部分明确','寡淡有证据，但混入糖度及咸乳酪差异'),('回归/糖度/睡眠交错','混杂','复合多条目文本和薄荷清淡同簇'),('可可/葡萄与饮用设计','混杂','产品名与分装容量提示混合'),('价格/包装/宣传知情','部分明确','宣传实物差异与杯型价格并存，需拆分'),('首次体验/加料/门店','混杂','难喝泛情绪与加料价格不同诉求'),('多次购买体验下降','混杂','一次两次属于叙事方式，非独立需求'),('口味品控与旧品复刻','部分明确','门店不一致有证据但与旧品回归混合')]
COARSE=[('综合口味与产品体验','混杂','104条覆盖味道、配料、分装等；不宜单一机会解释'),('甜度及饮用体验','部分明确','减糖证据明确，但混入冰量与配料口感'),('价格/服务/产品体验','混杂','价格证据存在，但64条跨包装、服务和口味')]
FINE=[('价格优惠与购买体验','部分明确','有加料超预算及优惠减少证据，但包装缺陷混入'),('浓淡/茶底/总体差评','混杂','产品茶名与情绪泛词驱动，包含旧品下架'),('旧品回归及供应','较明确','18/22旧标签为回归旧品；来源原句支持但部分只是状态陈述'),('甜度档位与不额外加糖','部分明确','减糖仍甜与三分糖寡淡并存，需求方向相反须分开'),('果肉/米麻薯与配方还原','部分明确','芒果果肉少酸、卖相和口味混合'),('碎渣/油腻/糊嘴等口感','较明确','碎沫喇嗓子、麻薯渣、糊嘴各有不同来源'),('寡淡与普通难喝','部分明确','白开水比喻可解释寡淡，仍有大量泛差评'),('偏甜与第一口甜度','较明确','9/11原标签为减少甜度，需保留摇匀前后区别'),('冰量与饮用配套','部分明确','少冰仍多有多来源；缺勺子仅1句，不能当成熟新主题'),('异味/臭味体验','较明确','多条不同来源出现怪味/臭味；仅主观口味，非卫生检测'),('旧配方/水果品项混合','混杂','棒打鲜橙、四季春等产品名不能单独代表需求'),('首次/再次购买叙事','混杂','第一次第二次词聚类，语义并非统一需求'),('柠檬可可葡萄品项','混杂','产品名与糖度/复刻多诉求交错'),('强烈情绪/咸硬体验','混杂','情绪强度与味道/原料硬度交错，非单一需求'),('睡眠/心慌与饮用时间','较明确','8/9原标签咖啡因；保留用户自述和不确定因果'),('系列新品/难喝反胃','混杂','巧克力与奶盖等产品名混合，不应命名为独立新品机会')]
EVIDENCE=[('减糖档位与基底/配料甜度','已有减少甜度/甜度可选的细分候选',['D0146-01','D0496-01'],'不额外加糖仍甜；不能据此推断配方真实含糖量或营养声称'),('异味与配方风味','已有口味改进的细分候选',['D0149-01','D0156-01','D0175-01'],'只能确认消费者异味体验；不能推断腐败、卫生不合格'),('碎渣/糊嘴等质地','已有口味改进/配料升级的细分候选',['D0135-01','D0213-01','D0262-01'],'不同配料成因未验证，先作为质地体验维度'),('少冰执行及冰量说明','已有少冰选项的细分候选',['D0160-01','D0363-01'],'两品牌不同文档；需门店规格/配方验证'),('冰淇淋饮用工具适配','已有包装改进的单例线索',['D0382-补01'],'只有1句，不能确认独立主题或市场机会'),('咖啡因/晚间睡眠体验','已有咖啡因主题的再发现',['D0458-01','D0485-01','D0492-补01'],'主观时间相关而非医学因果；一条明确说不确定有关'),('旧品回归','已有回归旧品主题的再发现',['D0096-01','D0333-01'],'部分是已下架事实，强度不等于新品机会'),('优惠可得性与加料总价','已有降低价格主题的细分候选',['D0032-01','D0541-01'],'与产品/服务成本、竞品及可承受价格进一步核对')]
def review():
 out=RUN/'review';out.mkdir(exist_ok=True);reviews=[];mapping=[]
 corpus={r['sentence_id']:r for r in read_csv(RUN/'data/corpus.csv')}
 for name,notes in zip(SELECT,[LDA,COARSE,FINE]):
  topics=read_csv(RUN/'trials'/name/'topics.csv');reps=read_csv(RUN/'trials'/name/'representatives.csv');a=read_csv(RUN/'trials'/name/'assignments.csv')
  for t in topics:
   tid=int(t['topic_id']);label,clarity,note=notes[tid];rs=[r for r in reps if int(r['topic_id'])==tid];members=[r for r in a if int(r['topic_id'])==tid]
   reviews.append({'trial':name,'topic_id':tid,'assigned_texts':len(members),'proposed_label':label,'semantic_clarity':clarity,'review_note':note,'keywords':t['keywords'],'representative_ids':' | '.join(r['sentence_id'] for r in rs),'representative_quotes':'\n'.join(r['sentence_id']+': '+r['raw_excerpt'] for r in rs),'legacy_labels_posthoc':json.dumps(dict(collections.Counter(r['legacy_topic_posthoc'] for r in members)),ensure_ascii=False),'reviewer':'AI assistant qualitative source review','human_signoff_status':'待组员人工签核','human_label':'','human_comment':''})
  for (tid,old),n in collections.Counter((r['topic_id'],r['legacy_topic_posthoc']) for r in a).items():mapping.append({'trial':name,'topic_id':tid,'legacy_label':old,'n':n,'usage':'posthoc descriptive only, not gold alignment accuracy'})
 write_csv(out/'topic_semantic_review.csv',list(reviews[0]),reviews);write_csv(out/'manual26_posthoc_mapping.csv',list(mapping[0]),mapping)
 evidence=[]
 for label,status,ids,caution in EVIDENCE:
  for sid in ids:
   r=corpus[sid];evidence.append({'candidate':label,'claim_status':status,'sentence_id':sid,'doc_id':r['doc_id'],'corpus_group_id':r['corpus_group_id'],'brand_primary':r['brand_primary'],'raw_excerpt':r['raw_excerpt'],'legacy_label':r['legacy_topic'],'caution':caution,'human_confirmed_new_theme':'NO; pending review'})
 write_csv(out/'need_evidence_candidates.csv',list(evidence[0]),evidence)
 # Reviewer workbook makes remaining human checks explicit, no invented human validation.
 from openpyxl import Workbook
 from openpyxl.styles import Alignment,PatternFill,Font
 from openpyxl.worksheet.datavalidation import DataValidation
 wb=Workbook();wb.remove(wb.active)
 for title,rs in [('逐主题审阅',reviews),('需求原句证据',evidence)]:
  ws=wb.create_sheet(title);ws.append(list(rs[0]));
  for r in rs:ws.append([r[k] for k in rs[0]])
  ws.freeze_panes='D2';ws.auto_filter.ref=ws.dimensions
  for cell in ws[1]:cell.fill=PatternFill('solid',fgColor='244563');cell.font=Font(color='FFFFFF',bold=True)
  for col in ws.columns:
   ws.column_dimensions[col[0].column_letter].width=24
   for c in col[1:]:c.alignment=Alignment(wrap_text=True,vertical='top')
  for i in range(2,ws.max_row+1):ws.row_dimensions[i].height=70
  if title=='逐主题审阅':
   for key in ['review_note','representative_quotes']:ws.column_dimensions[ws.cell(1,list(rs[0]).index(key)+1).column_letter].width=65
   dv=DataValidation(type='list',formula1='"同意,需修改,不确定"');ws.add_data_validation(dv);idx=list(rs[0]).index('human_label')+1;dv.add(f'{ws.cell(1,idx).column_letter}2:{ws.cell(1,idx).column_letter}{ws.max_row}')
 wb.save(out/'主题语义与原句证据_待组员签核.xlsx')
 return reviews,evidence

def visuals(reviews):
 import numpy as np
 import matplotlib
 matplotlib.use('Agg')
 import matplotlib.pyplot as plt
 from matplotlib.font_manager import FontProperties
 font=FontProperties(fname='C:/Windows/Fonts/msyh.ttc');plt.rcParams['font.family']=font.get_name();plt.rcParams['axes.unicode_minus']=False
 metrics=[load(RUN/'trials'/c['id']/'metrics.json') for c in load(RUN/'protocol.json')['configs']];fig,axes=plt.subplots(2,2,figsize=(14,10))
 # Every seed retained. Colors parameter based; the protocol-selected seed is marked.
 for method,color,marker in [('lda','#337AB7','o'),('bertopic','#CF6737','s')]:
  ms=[m for m in metrics if m['config']['method']==method]
  axes[0,0].scatter([m['topic_count'] for m in ms],[m['coherence_c_npmi'] for m in ms],label=method,color=color,marker=marker)
  axes[0,1].scatter([m['topic_diversity'] for m in ms],[m['coherence_c_npmi'] for m in ms],label=method,color=color,marker=marker)
 axes[0,0].set(xlabel='实际主题数',ylabel='滑窗 c_npmi（越高越好）',title='18组完整结果');axes[0,0].legend()
 axes[0,1].set(xlabel='主题多样性（top10）',ylabel='滑窗 c_npmi',title='多样性与一致性');axes[0,1].legend()
 stability=load(RUN/'stability.json');labels=[x['method']+str(x['parameter_value']) for x in stability];xx=np.arange(len(labels));axes[1,0].bar(xx-.18,[x['keyword_jaccard_mean'] for x in stability],.36,label='匹配关键词Jaccard');axes[1,0].bar(xx+.18,[x['ari_common_inliers_mean'] for x in stability],.36,label='共同非离群文本ARI');axes[1,0].set_xticks(xx,labels,rotation=25);axes[1,0].set(title='三随机种子稳定性（粗粒度影响结果）');axes[1,0].legend()
 for name,color in [('bertopic_m25_s42_zh','#CF6737'),('bertopic_m8_s42_zh','#449981')]:
  a=read_csv(RUN/'trials'/name/'assignments.csv');counts=collections.Counter(int(r['topic_id']) for r in a);ys=sorted(counts);axes[1,1].plot(ys,[counts[y] for y in ys],marker='o',label=name,color=color)
 axes[1,1].set(xlabel='主题ID（-1为离群）',ylabel='文本数',title='主选3主题与辅助16主题分布');axes[1,1].legend(fontsize=8)
 fig.tight_layout();fig.savefig(RUN/'visualizations/topic_comparison.png',dpi=180);fig.savefig(RUN/'visualizations/topic_comparison.svg');plt.close(fig)
 # Separate keyword and distribution artifact for each reviewed model.
 for name in SELECT:
  r=[r for r in reviews if r['trial']==name];fig,ax=plt.subplots(figsize=(12,max(4,len(r)*.42)))
  ax.barh([f"T{x['topic_id']} {x['proposed_label']}" for x in r],[x['assigned_texts'] for x in r]);ax.invert_yaxis();ax.set(xlabel='分配文本数（不含离群）',title=name+'：原句审阅暂定名称');fig.tight_layout();fig.savefig(RUN/'visualizations'/f'{name}_distribution.png',dpi=160);plt.close(fig)
 from sklearn.decomposition import PCA
 import plotly.graph_objects as go
 corpus=read_csv(RUN/'data/corpus.csv');xy=PCA(n_components=2,svd_solver='full',random_state=42).fit_transform(np.load(RUN/'embeddings.npy'));figure=go.Figure();groups=[]
 for name in SELECT:
  a=read_csv(RUN/'trials'/name/'assignments.csv');labels=sorted({int(r['topic_id']) for r in a});indices=[]
  for tid in labels:
   ii=[i for i,r in enumerate(a) if int(r['topic_id'])==tid];indices.append(len(figure.data));label=next((x['proposed_label'] for x in reviews if x['trial']==name and x['topic_id']==tid),'离群')
   figure.add_trace(go.Scatter(x=xy[ii,0],y=xy[ii,1],mode='markers',name=f'T{tid} {label}',visible=name==SELECT[0],marker={'size':7,'opacity':.75},text=[html.escape(corpus[i]['sentence_id']+' | '+corpus[i]['brand_primary']+' | '+corpus[i]['raw_excerpt']) for i in ii],hovertemplate='%{text}<extra>%{fullData.name}</extra>'))
  groups.append(indices)
 buttons=[]
 for name,indices in zip(SELECT,groups):buttons.append({'label':name,'method':'update','args':[{'visible':[i in indices for i in range(len(figure.data))]},{'title':name+'（同一嵌入PCA仅供浏览，非质量评价）'}]})
 figure.update_layout(title=SELECT[0]+'（同一嵌入PCA仅供浏览）',updatemenus=[{'buttons':buttons,'x':0,'y':1.16}],height=760,xaxis_title='PC1',yaxis_title='PC2')
 plot=figure.to_html(full_html=False,include_plotlyjs=True)
 table='<table><thead><tr><th>模型/主题</th><th>暂定名称</th><th>关键词</th><th>原句语义检查</th></tr></thead><tbody>'
 for r in reviews:table+='<tr>'+''.join('<td>'+html.escape(str(v)).replace('\n','<br>')+'</td>' for v in [r['trial']+'/'+str(r['topic_id']),r['proposed_label'],r['keywords'],r['review_note']+'\n'+r['representative_quotes']])+'</tr>'
 page='<!doctype html><meta charset="utf-8"><title>D模块主题实验独立浏览</title><style>body{font-family:Microsoft YaHei,sans-serif;margin:24px}table{border-collapse:collapse}td,th{border:1px solid #ccc;padding:8px;vertical-align:top}th{background:#eee}</style><h1>311条历史需求摘录：主题模型浏览</h1><p>18组实验保留。下方三个配置供审阅；名称为AI辅助原句审阅建议，尚待组员签核。-1离群不是无需求。现有26个人工主题未被替换。</p>'+plot+table+'</tbody></table>'
 (RUN/'visualizations/主题模型交互浏览.html').write_text(page,encoding='utf-8')
 dump(RUN/'visualizations/visualization_metadata.json',{'scatter_projection':'PCA2 on shared311x384 embeddings; not the 5D UMAP used for clustering','no_application_file_modified':True,'html_self_contained':True,'names':'assistant provisional descriptions, not manual gold'})

def report(reviews,evidence):
 p=load(RUN/'protocol.json');sel=load(RUN/'selection.json');audit=load(RUN/'data_audit.json');st=load(RUN/'stability.json');v=load(RUN/'independent_verification.json');emb=load(RUN/'embedding_execution.json');env=load(RUN/'environment.json')
 ms={name:load(RUN/'trials'/name/'metrics.json') for name in SELECT};qr=load(BASE/'runs/20261213_five_brand_qwen_reparse_v2/metrics.json')
 text='''# D模块：LDA与BERTopic消费者需求主题挖掘实际实验报告

本轮实际完成18组有效训练：LDA 9组、BERTopic 9组。仅做已有需求摘录上的探索性无监督建模，未读取独立250句正文或答案，未继续调整分类F1，未修改D页面、原26主题和其他组员代码。BERT seed42仍只是开发阶段候选，不能称为独立测试赢家。

## 1. 语料审查与边界

页面doc_needs.csv为399条标准记录；历史need_sentences_400_confirmed.csv为400段摘录、391个来源文档。build_needs_output.py按(doc_id,need_type_gold,topic_label_gold)聚合，其中一组包含两段，以“ || ”连接；故399与400不是丢失一条。原26主题由人工字段topic_label_gold映射ID，keywords也是主题名，并非旧BERTopic结果。

两种模型统一使用400段中符合分词质量条件的311段（303个来源文档），词表788。89段因不足2个有效中文词排除，不代表无需求。来源快照与逐条排除理由均保存。归一化精确重复0、近重复阈值0.9下命中0，来源品牌冲突0、独立测试预留讨论串交集0。这里只检查预留组ID，没有打开盲测材料。

保持原人工摘录边界，不扩展全文、不自动复制文档级标签或二次切句，9段包含多个强标点分句，因此是“需求摘录级”而非严格单句。当前text_clean中1段N0091不能完整归一化对齐（残缺表情标记等版本差异），保留原摘录并在corpus_audit_all400.csv标记，不擅自修正文意。来源全文仅保存所选391文档用于溯源。历史标注存在单人/AI辅助限制，293条review_status仅称“原表标签；人工确认范围以原文件为准”，不能据文件名把全400条认定为重新独立人工金标准。

311条品牌分布：喜茶51、蜜雪冰城70、霸王茶姬58、茉莉奶白61、一点点71。旧类型400条分布：痛点312、期待42、未满足41、建议5。该语料是历史筛选正例，口味类占比大，经过短句过滤，不能推断市场需求频率或新分类模型端到端效果；也没有把当前BERT预测混入语料。历史已暴露语料可用于探索，不能反过来用于盲测选择规则。

B模块当前主版本summary.json仍标partial，TF-IDF+LR文档情感为临时预标注，benchmark注明583条临时标注。本轮不据此筛负面，不混用队友main2情感版本，不生成正式“负评痛点比例”。

## 2. 固定环境、模型与全部尝试

新建.venv-topics；主题依赖安装在该目录，PyTorch/Transformers通过只读.pth复用.venv-bert，不向原环境安装或升级。requirements.lock.txt/environment.json及安装日志已留档；这不是完全可搬移独立环境，迁移时须重建共享依赖路径或自行完整安装。原BERT/TF-IDF环境冻结清单前后核验见environment_verification.json。

LDA为scikit-learn LatentDirichletAllocation（非gensim），batch、40次迭代、K=6/10/14、默认先验1/K、n_jobs=1。jieba HMM=False，中文词长≥2、品牌及通用奶茶词作为固定停用词，CountVectorizer unigram/min_df1/max_df0.85。词表与语料统一，未用旧26类训练。

BERTopic0.17.4；句向量sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2，固定revision e8f8c211226b894fcb81acc59f3b34ba3efd5f42；官方源元数据/模型卡/权重SHA256保留（模型卡Apache-2.0）。sentence-transformers3.4.1、torch2.11.0+cu128、Transformers4.57.6。CUDA FP32编码311×384归一化向量，原生128token，无任何文本截断/分块。UMAP n_neighbors15/n_components5/min_dist0/n_epochs200/metric=cosine/n_jobs1；HDBSCAN min_cluster_size8/15/25、min_samples3、euclidean、eom；c-TF-IDF同一788词表、top10、不强制主题数、不回收离群。protocol中通用metric=euclidean指HDBSCAN，实际UMAP cosine在9个保存模型中已验证。

每配置随机种子42/2026/20261212。预设选择仅比较seed42同方法配置，最大NPMI，其次多样性、覆盖率、配置顺序；其他种子仅检查稳定性。辅助细粒度配置固定取最小min_cluster_size8的seed42，不冒充主指标赢家。

保留技术失败：topics_v1在拟合前因min_df2导致空行终止（INIT_FAILED）；新建topics_v2固定min_df1后才开始训练。v2首个BERTopic默认English内部预处理丢中文导致NaN，失败目录bertopic_m8_s42与日志保留；显式multilingual修复后以_zh后缀新建9组。该修复在无有效BER分数时进行，旧protocol_before_chinese_language_correction.json保留。未覆盖失败记录。

## 3. 同口径评价及真实结果

Coherence使用自实现滑窗c_npmi，不是c_v：同311段分词，窗口20词，短段一个窗口，总324窗口；每主题top10的45词对计算 ln(Pij/(Pi*Pj)) / -ln(Pij)，不共现=-1、不平滑，Pij=1约定1；先主题内均值，再主题间不加权均值，剔除离群主题。Topic Diversity=top10不同词数/全部top10词数。模型都在该语料拟合，指标是样本内无监督诊断，不是准确率/独立测试。短稀疏摘录导致所有配置NPMI为负，绝对质量有限；主题数不同也影响解释和覆盖率，不能只挑一个指标宣布全面胜出。

|配置|角色|主题数|离群|c_npmi↑|多样性↑|拟合保存秒|进程峰值RSS MiB|
|---|---|---:|---:|---:|---:|---:|---:|
'''
 for name,role in zip(SELECT,['LDA主选','BERTopic主选','BERTopic细粒度辅助']):
  m=ms[name];text+=f"|{name}|{role}|{m['topic_count']}|{m['outlier_count']}/311 ({m['outlier_ratio']:.2%})|{m['coherence_c_npmi']:.6f}|{m['topic_diversity']:.6f}|{m['seconds_fit_save_excludes_import_and_evaluation']:.3f}|{m['cpu_peak_rss_bytes']/2**20:.1f}|\n"
 text+='''
LDA主选14主题，略高于主选BERTopic的NPMI（差约0.00357），但逐主题原句检查多为混杂，跨种子不稳定。BERTopic主选仅3个很宽泛的簇，解释粒度不足。辅助16主题中，旧品回归、睡眠体验、异味、碎渣口感等较明确，但其余含泛差评/产品名混杂，且65段离群（20.90%）。离群不等于无需求；主选3主题把8/9个旧咖啡因类文本放到离群，说明较小/重要需求会被大簇参数隐藏。

全部18组如下，未只保留最好seed：

|配置|主题数|离群数|c_npmi|多样性|秒|
|---|---:|---:|---:|---:|---:|
'''
 for c in p['configs']:
  m=load(RUN/'trials'/c['id']/'metrics.json');text+=f"|{c['id']}|{m['topic_count']}|{m['outlier_count']}|{m['coherence_c_npmi']:.6f}|{m['topic_diversity']:.6f}|{m['seconds_fit_save_excludes_import_and_evaluation']:.3f}|\n"
 text+='''
## 4. 稳定性与资源

三seed两两比较，关键词Hungarian最大Jaccard匹配，未匹配主题计0、除以较大主题数；同时报告全部文本ARI和“两次都非离群”ARI，避免把共同离群误当一致。仅随机种子稳定性，不等于重抽样稳定性或泛化置信区间；粗粒度主题更易稳定。

|方法参数|主题数(3seed)|匹配词Jaccard|全体ARI|共同非离群ARI|NPMI均值±样本标准差|
|---|---|---:|---:|---:|---|
'''
 for x in st:text+=f"|{x['method']} {x['parameter_name']}={x['parameter_value']}|{x['topic_counts']}|{x['keyword_jaccard_mean']:.6f}|{x['ari_all_mean']:.6f}|{x['ari_common_inliers_mean']:.6f}|{x['npmi_mean']:.6f} ± {x['npmi_sample_std']:.6f}|\n"
 text+='''
LDA CPU单组拟合保存约0.8–1.1秒（不含导入/评价）；BERTopic约19–21秒，计时区间含其首次方法导入/UMAP编译等，不含解释器启动/评价。字段名原称excludes_import，但BERTopic的导入实际位于计时内，因此这里明确纠正测量解释，不能把差值完全归因算法。两者进程RSS含已有导入基线，非纯算法增量；50ms采样可能漏瞬时峰值。

共享CUDA句向量加载编码2.706秒，仅计算一次，峰值allocated约515.4MiB；聚类在CPU。LDA模型约0.18MB，BERTopic pickle约0.67MB，部署BER还需句向量模型约470.6MB，不能只报告小pickle。峰值GPU仅embedding阶段实测，无API调用/费用，电费和硬件摊销未测。完整模型与依赖保存，pickle只供本项目可信产物重载。

## 5. 原句定性检查与需求解释

review/topic_semantic_review.csv逐一审阅主选LDA14、主选BER3、辅助BER16共33主题，保留关键词、代表句、旧标签事后交叉表、混杂说明及待人工签核列。此处为开发助手的原句定性检查，不冒称组员已人工通过，更不是主题分类金标准。旧26类仅事后帮助阅读，不参与拟合/命名优化。代表句按模型置信度保存：LDA概率与HDBSCAN成员强度不可跨方法比较，BER并列分数时顺序不表示更典型。

有明确原句证据的候选细分：

'''
 for label,status,ids,caution in EVIDENCE:
  es=[r for r in evidence if r['sentence_id'] in ids];text+=f"### {label}\n\n{status}；{len(set(r['doc_id'] for r in es))}个不同来源文档、{len(set(r['corpus_group_id'] for r in es))}个来源讨论组。不同文档也可能属于同一讨论组，证据不应按句数当独立消费者数。{caution}。\n\n"
  for r in es:text+=f"- `{r['sentence_id']}` / `{r['doc_id']}` / {r['brand_primary']}：{r['raw_excerpt']}\n"
 text+='''
这些只是对已有大类的细化线索，未证实26类之外的全新需求。缺勺子尤其只有一个来源，不应为它制造新品方向。主题词不能替代证据句；泛词、产品名和叙事簇不予包装成需求。

## 6. 应用决策及交付缺口

建议保持现有26个人工主题作为当前系统主口径，BERTopic m8 seed42的16主题作为离线辅助发现/复核视图，LDA作为课程对照。此次不把3主题或16主题直接写入页面；先由组员签核、拆分混合簇，保留离群逐条检查，再建立人工主题新版本。不要把“模型返回主题=已人工定义主题”，也不要自动将全部普通差评解释成特定配方要求。

痛点可用原句描述；未满足需求需要确认“当前选项仍不满足”的语境；新品机会须结合已确认B情感版本、统一doc_id、竞品可得性、同来源去重和业务可行性。现有机会图是频率×(1+痛点/未满足类型比例)等规则组合，并非已校准情感模型。频率高不能单独推出未满足或新品机会，本轮未生成替代机会分数。

后续待办：①组员签核33主题/原句证据，复查89短摘录和N0091源文差异、旧400人工确认范围；②B负责人确认正式情感文件/版本/ID后再做负面语境和竞品证据连接；③冻结分类候选、阈值和推理/解析协议，确认独立250的双人标注与仲裁、冻结组边界，授权后才一次统一独立测试（本轮未访问）；④完成人工主题版本、机会图证据规则与新品建议的审阅；⑤获准后再集成UI、验证筛选/数据ID联动，整理最终报告、依赖锁与运行说明。当前完成的是开发分类比较+主题探索，不等于D模块最终全部交付。

## 7. Qwen v2仅重解析附录

'''
 text+=f"另存runs/20261213_five_brand_qwen_reparse_v2，仅接受原严格JSON、完整裸0/1、完整代码块内合法单字段JSON；不从理由猜标签，保留原回退0。56个格式失败全部恢复（55裸数字、1围栏），新生成token0/API费用0，改变36条预测。F1 {qr['strict_v1']['f1']:.6f}→{qr['candidate']['f1']:.6f}，Recall {qr['strict_v1']['recall']:.6f}→{qr['candidate']['recall']:.6f}，FP67→95、FN16→8。解析可用性提升而判别更差，不推荐替代v1或BERT42。此策略因已知格式问题事后提出，只是开发候选；原四方法主成绩/原始输出/哈希均不覆盖。\n"
 text+='''
## 8. 保存、复算及复现

independent_verification.json独立扫描324窗口重算18组NPMI/多样性，读取全部逐条分配；9个LDA重载transform重现311条概率和分配；9个BERTopic重载验证topics_/关键词权重/cTFIDF有限值/UMAP坐标/词表；没有把approximate_predict称作重新训练复现。18组稳定性配对的ARI用独立计数公式复算，关键词匹配复算，2个合成NPMI边界案例通过。681个冻结分类文件、16个原页面/数据文件和13个embedding来源文件哈希核验通过（最终文件完整性以final_verification.json为准）。

目录：data/语料快照与审核；trials/各组完整模型/参数/分配/关键词/代表句/质量指标；logs与setup_logs_topics/executions/实际运行记录；review/逐主题审阅及证据Excel；visualizations/PNG、SVG、自包含交互HTML；code/执行源码；requirements.lock.txt/environment.json；final_artifact_sha256.json。交互页是独立实验浏览文件，不是D前端改动。

复现时在根目录用.venv-topics/Scripts/python.exe -X utf8运行verify_topic_experiments.py，读取保存模型/指标。训练脚本run_topic_experiments_zh.py trial --id原ID为不可覆盖保护；如确需重训，应复制脚本、另设新run目录和冻结新协议，执行init、embed及protocol列出的18个trial；不要删除完成目录重跑。advance_topic_experiments.py为有超时限制的单步包装。所有尝试保留，变更参数不得覆盖本轮。
'''
 (RUN/'D模块_LDA与BERTopic主题挖掘对比报告.md').write_text(text,encoding='utf-8')
 (RUN/'README.md').write_text('# 独立主题实验产物\n\n请先读D模块_LDA与BERTopic主题挖掘对比报告.md。语义名称待组员签核；不读取盲测。主选LDA14、BERTopic3；辅助BERTopic16。数据311段/303文档，89短摘录排除。完整18组及技术失败保留。\n\n原26主题及D页面未变。审阅Excel在review，交互HTML在visualizations。运行与验证入口见报告第8节。\n',encoding='utf-8')
 print('REPORT_REVIEW_VISUALS_COMPLETE',len(reviews),len(evidence))
def main():
 reviews,evidence=review();visuals(reviews);report(reviews,evidence)
if __name__=='__main__':main()
