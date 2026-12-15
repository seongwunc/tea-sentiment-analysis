// Business-only presentation adapter. It never writes original HTML or experiment data.
export const NEEDS_BUSINESS_CSS = `
/* Scoped compact presentation for the three existing panels only. */
#needClues.business-clues{display:flex;flex-direction:column;gap:5px}
.clue-row{display:grid;grid-template-columns:minmax(0,1.5fr) minmax(40px,1fr) 48px;gap:14px;align-items:center;text-align:left;padding:10px 12px;border:1px solid transparent;border-radius:5px;background:transparent;color:var(--ink);cursor:pointer;font-size:13px}
.clue-row:hover,.clue-row[aria-pressed="true"]{background:var(--mint);border-color:var(--line)}.clue-row:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
.clue-name{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.clue-bar{height:5px;background:var(--line);border-radius:4px;overflow:hidden}.clue-bar i{height:100%;display:block;background:var(--accent)}
.clue-toggle{display:flex;gap:8px;align-items:center;font-size:12px;color:var(--muted);margin:10px 0}
#clueDetail:empty{display:none}#clueDetail{margin-top:16px;padding:16px;border-top:1px solid var(--line);font-size:13px;line-height:1.9}#clueDetail blockquote{margin:10px 0;padding:12px;background:var(--mint);border-left:2px solid var(--accent)}#clueDetail small{display:block;overflow-wrap:anywhere}
#evidence{display:grid;grid-template-columns:1fr;gap:12px}#evidence .quote{margin:0;padding:16px}#evidence .quote>p{line-height:1.9;font-size:15px}#evidence details p{max-height:260px;overflow:auto;white-space:pre-wrap;overflow-wrap:anywhere}
.product-clue{padding:16px}.product-clue h4{font-size:18px}.product-clue p,.product-clue li{font-size:13px;line-height:1.8}.product-clue .source-count{font-size:13px}
.product-clue .improvement-quotes{margin-top:12px}.business-method{margin:16px 0;color:var(--muted);font-size:12px}.business-method>summary{cursor:pointer}
@media(max-width:700px){.clue-row{grid-template-columns:minmax(0,1fr) 55px 42px;gap:8px}.business-controls input{min-width:0}}

.product-clue{padding:20px;border:1px solid var(--line);border-radius:8px;min-width:0;background:var(--surface)}
.product-clue h4{font-size:19px;margin:0 0 12px;color:var(--accent)}
.product-clue p,.product-clue li{font-size:14px;line-height:1.85}.product-clue ul{padding-left:20px;margin:8px 0}
.product-clue .source-count{font-size:14px;color:var(--muted);margin:8px 0 14px}.product-clue .source-count strong{font-weight:600;color:var(--ink)}
.product-clue summary{cursor:pointer;color:var(--accent);font-weight:600;line-height:1.8}
.product-clue summary:focus-visible{outline:2px solid var(--accent);outline-offset:4px}
.product-clue blockquote{margin:12px 0 8px;padding:10px 12px;border-left:2px solid var(--accent);background:var(--mint);white-space:pre-wrap;line-height:1.85;font-size:14px}
.product-clue small{display:block;font-size:12px;color:var(--muted);line-height:1.9;overflow-wrap:anywhere}
.product-clue .business-controls{display:grid;grid-template-columns:1fr;gap:8px}.product-clue input{min-width:0;width:100%;box-sizing:border-box}
.product-clue select{width:100%}.product-clue .source-body{max-height:280px;overflow:auto;white-space:pre-wrap;overflow-wrap:anywhere;font-size:13px;line-height:1.9;margin:10px 0}
.product-clue .quote-item{border-bottom:1px solid var(--line);padding-bottom:12px;margin-bottom:12px}
#productClueScope{padding:10px 0;font-size:13px;line-height:1.9;color:var(--muted)}
@media(max-width:1100px){#ideas.finding-row{grid-template-columns:1fr}}

.business-note{padding:14px 18px;margin:18px 24px;border-left:3px solid var(--accent);background:var(--mint);line-height:1.8;color:var(--ink)}
.business-controls{display:flex;gap:12px;flex-wrap:wrap;align-items:end;margin:16px 0}
.business-controls label{display:grid;gap:6px;color:var(--muted);font-size:13px}
.business-controls input,.business-controls select{padding:9px;border:1px solid var(--line);border-radius:6px;max-width:100%;background:var(--surface);color:var(--ink)}
.business-controls input{min-width:230px}.business-pagination{display:flex;gap:14px;align-items:center;margin:16px 0;flex-wrap:wrap}
.business-pagination button,.business-link{background:var(--mint);color:var(--accent);padding:8px 12px;border:1px solid var(--line);border-radius:6px;cursor:pointer}
.business-pagination button:disabled{opacity:.45;cursor:default}.business-muted{color:var(--muted);font-size:13px;line-height:1.8}
.business-pain-grid,.business-clues{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:14px}
.business-pain-grid article,.business-clues article{padding:16px;border:1px solid var(--line);border-radius:8px}
.business-clues button{margin-top:12px}.quote small{overflow-wrap:anywhere}.business-error{color:#a42323}
`;


export const NEEDS_BUSINESS_JS = String.raw`
(function(){
  const doc=document, byId=id=>doc.getElementById(id);
  const overview=byId('types'), oldTopics=byId('topics'), opportunities=byId('opportunity'), evidence=byId('trend');
  if(!overview||!oldTopics||!opportunities||!evidence)throw Error('Missing original business sections');
  const title=(node,label,kicker)=>{node.dataset.businessSection=label;node.querySelector('.sec-title').textContent=label;node.querySelector('.sec-label').textContent=kicker;};
  title(overview,'消费者需求概览','01 · Consumer Needs');
  title(opportunities,'需求机会与变化','03 · Opportunities & Change');
  title(evidence,'消费者证据与改进建议','04 · Evidence & Actions');
  overview.querySelector('.cols').appendChild(byId('topicChart').closest('.panel'));
  oldTopics.previousElementSibling?.classList.contains('div') && oldTopics.previousElementSibling.remove();
  oldTopics.remove();
  const brands=doc.createElement('section');brands.id='brands';brands.className='section';brands.dataset.businessSection='品牌需求差异';
  brands.innerHTML='<p class="sec-label">02 · Brand Differences</p><h2 class="sec-title">品牌需求差异</h2><p class="sec-desc">五品牌对照使用同一历史摘录范围。表格主题随报告内品牌选择变化；各品牌痛点卡片始终并列比较，数量不能外推为全量消费者比例。</p><div class="cols"></div>';
  const hr=doc.createElement('hr');hr.className='div';opportunities.before(hr,brands);
  brands.querySelector('.cols').appendChild(byId('heatmap').closest('.panel'));
  const pain=doc.createElement('div');pain.className='panel wide';pain.innerHTML='<h3 class="panel-title">主要痛点差异</h3><div class="business-pain-grid" id="brandPain"></div>';brands.querySelector('.cols').appendChild(pain);
  opportunities.querySelector('.cols').appendChild(byId('trendChart').closest('.panel'));
  evidence.querySelector('.sec-desc').textContent='按正式主题、关键词和页码查询消费者原句；可展开来源全文。历史摘录与清理后的补充证据分开标明，不改写人工标签。';
  const note=doc.createElement('p');note.className='business-note';note.textContent='历史图表口径：400段需求摘录、391个来源文档，标准记录合并后399条，正式主题为原26个人工主题。机会图沿用历史痛点/未满足标签的相对统计；B模块正式情感版本未统一，本页没有生成新版正式机会分数。报告内品牌按钮筛选历史图表；系统顶部条件仅筛选下方清理后补充证据。';
  doc.querySelector('header').after(note);
  opportunities.querySelector('.sec-desc').textContent='历史需求频次与痛点/未满足占比的相对分布，仅辅助样本内排序；不等于经过正式情感版本验证的未满足需求或新品机会。';
  opportunities.querySelector('#opportunityChart').previousElementSibling.textContent='历史需求机会分布';
  const nav=doc.querySelector('.nav-inner');nav.innerHTML='<span class="cap">需求洞察 / 03</span>'+[['types','01 消费者需求概览'],['brands','02 品牌需求差异'],['opportunity','03 需求机会与变化'],['trend','04 消费者证据与改进建议']].map(([id,t])=>'<a href="#'+id+'">'+t+'</a>').join('');
  const scopeNote=doc.createElement('p');scopeNote.className='business-muted';scopeNote.id='supplementScope';scopeNote.textContent='细分需求线索已与统一来源数据核对，可查看原句及其来源信息。';
  const clueBox=doc.createElement('div');clueBox.className='panel wide';clueBox.innerHTML='<h3 class="panel-title">细分需求线索</h3><p class="business-muted">探索语料共310段摘录、302篇来源文档，与历史400段正式原句分开统计。原26类人工主题仍为正式口径，细分线索不新增正式类别，也不证明需求尚未满足。</p><div class="business-clues" id="needClues"></div>';clueBox.prepend(scopeNote);opportunities.querySelector('.cols').appendChild(clueBox);
  const quotePanel=byId('evidence').closest('.panel');
  quotePanel.querySelector('.panel-title').textContent='消费者原句查询';
  const controls=doc.createElement('div');controls.className='business-controls';controls.innerHTML='<label>证据范围<select aria-label="证据范围" id="evidenceSource"><option value="historical">历史需求摘录（400段）</option><option value="supplement">清理后补充证据（随系统顶部筛选）</option></select></label><label>正式主题<select aria-label="原句主题筛选" id="evidenceTopic"><option value="">全部主题</option></select></label><label>搜索原句或来源ID<input id="evidenceSearch" aria-label="原句搜索" type="search" placeholder="输入关键词或文档ID"></label>';
  byId('evidence').before(controls);
  const info=doc.createElement('p');info.className='business-muted';info.id='evidenceCount';byId('evidence').before(info);
  const pager=doc.createElement('div');pager.className='business-pagination';pager.setAttribute('aria-label','原句分页');pager.innerHTML='<button type="button" id="prevEvidence">上一页</button><span id="evidencePage"></span><button type="button" id="nextEvidence">下一页</button>';byId('evidence').after(pager);
  let activeReaderClue=null;
  let page=1, supplemental=[], supplementalDocs=new Map(),supplementalTopics=[];
  const pageSize=2;
  function scopeRows(){return byId('evidenceSource').value==='historical'?getRows():(activeReaderClue?supplemental.filter(r=>activeReaderClue.has(r.id)):supplemental);}
  function repopulateTopics(){
    const select=byId('evidenceTopic'), previous=select.value;
    select.innerHTML='<option value="">全部主题</option>'+[...new Set(scopeRows().map(r=>r.topic))].sort((a,b)=>a.localeCompare(b,'zh-CN')).map(t=>'<option value="'+esc(t)+'">'+esc(t)+'</option>').join('');
    select.value=[...select.options].some(o=>o.value===previous)?previous:'';
  }
  function renderQuotes(){
    if(byId('readerBrand'))byId('readerBrand').disabled=byId('evidenceSource').value!=='historical';
    const query=byId('evidenceSearch').value.trim().toLocaleLowerCase(),topic=byId('evidenceTopic').value;
    const list=scopeRows().filter(r=>(!topic||r.topic===topic)&&(!query||[r.sentence,r.doc,r.id,r.brand].join(' ').toLocaleLowerCase().includes(query)));
    const totalPages=Math.max(1,Math.ceil(list.length/pageSize));page=Math.min(page,totalPages);
    byId('evidenceCount').textContent='命中 '+list.length+' 段原句、'+uniqueDocs(list)+' 个来源文档；每页 '+pageSize+' 段。'+(byId('evidenceSource').value==='historical'?'历史摘录保留原标签。':'清理后补充证据保留原26类归属，受系统顶部筛选约束。');
    byId('evidence').innerHTML=list.slice((page-1)*pageSize,page*pageSize).map(r=>{
      const full=productRows?.find(x=>x.doc===r.doc)||supplementalDocs.get(r.doc);
      return '<article class="quote" data-evidence-id="'+esc(r.id)+'"><p>“'+esc(r.sentence)+'”</p>'+contextNote(r.id)+'<small>来源文档主品牌：'+esc(r.brand)+' · '+esc(r.topic)+' / '+esc(r.type)+' · '+esc(r.month||'日期缺失')+'<br>原句 '+esc(r.id)+' · 来源 '+esc(r.doc)+'</small><details><summary>来源追溯</summary><p>'+esc(full?.source_text||full?.doc_text||'当前清理后补充范围未收录此来源全文；请依据上述文档ID在统一来源数据中追溯，未用其他文本补填。')+'</p><p class="business-muted">品牌为来源文档主品牌，不自动代表观点品牌或需求涉及品牌。</p></details></article>';
    }).join('')||'<p>没有匹配的消费者原句，请调整主题或搜索条件。</p>';
    byId('evidencePage').textContent='第 '+page+' / '+totalPages+' 页';byId('prevEvidence').disabled=page===1;byId('nextEvidence').disabled=page===totalPages;
  }

  const productTitle=byId('ideas').previousElementSibling;
  productTitle.textContent='基于消费者反馈的产品改进线索';
  const productIntro=doc.createElement('p');productIntro.className='business-muted';
  productIntro.textContent='消费者反馈 → 改进方向 → 建议验证行动。点击卡片内原句入口查看证据。';
  const productScope=doc.createElement('p');productScope.id='productClueScope';
  byId('ideas').before(productIntro,productScope);
  let productRows=null,productError='',productBrand='';
  const productStates=new Map();
  const productPlans=[
    {topic:'减少甜度',title:'甜度调节与低糖选择',feedback:'糖度选择与实际甜感存在差异；偏甜、偏淡需分开核对。',actions:['调查甜度偏好，核对糖度档位与实际甜感。']},
    {topic:'回归旧品',title:'旧品回归',feedback:'明确回归诉求、怀念及下架讨论并存，不能等同。',actions:['调查具体旧款购买意愿，再评估限时返场。']},
    {topic:'口味改进',title:'口味与制作体验优化',feedback:'风味、浓淡和口感反馈，不代表已证实制作或配方错误。',actions:['收集配料偏好，结合产品与批次核查风味差异。']}
  ];
  function productMatches(topic){
    return (productRows||[]).filter(r=>r.topic===topic&&(selected==='全部品牌'||r.brand===selected));
  }
  function renderProductEvidence(topic){
    const index=productPlans.findIndex(p=>p.topic===topic),state=productStates.get(topic),container=byId('productEvidence'+index);
    if(!state||!container)return;
    const query=state.query.trim().toLocaleLowerCase();
    const filtered=productMatches(topic).filter(r=>(state.kind==='all'||r.hint.group===state.kind)&&(!query||[r.sentence,r.doc,r.id,r.brand,r.hint.label].join(' ').toLocaleLowerCase().includes(query)));
    const pages=Math.max(1,Math.ceil(filtered.length/3));state.page=Math.min(state.page,pages);
    container.innerHTML='<p class="business-muted">命中 '+filtered.length+' 段原句、'+uniqueDocs(filtered)+' 篇来源文档；每页最多3条。表达性质为措辞规则提示，需结合全文核对，不是新增人工确认标签。</p>'+filtered.slice((state.page-1)*3,state.page*3).map(r=>
      '<div class="quote-item" data-product-sentence="'+esc(r.id)+'"><blockquote>“'+esc(r.sentence)+'”</blockquote><small>文档主品牌：'+esc(r.brand||'未知（A模块字段缺失）')+'；不自动代表观点品牌或需求涉及品牌。<br>来源文档ID：'+esc(r.doc)+'<br>原句ID：'+esc(r.id)+' · 原需求类型：'+esc(r.type)+'<br>正式需求主题：'+esc(r.topic)+'<br>发表日期（A模块来源字段）：'+esc(r.date||'缺失，未使用月份补造日期')+'<br>品类（A模块来源字段）：'+esc(r.categories||'未标注')+'<br>表达性质：'+esc(r.hint.label)+(r.hint.matched?'；命中措辞：“'+esc(r.hint.matched)+'”':'')+'</small>'+(r.source_text?'<details class="product-source"><summary>查看来源全文（清洗正文）</summary><div class="source-body">'+esc(r.source_text)+'</div><small>A模块text_clean清洗正文，非原网页；原句仍按历史摘录保留，未改写。</small></details>':'<p class="business-muted">A模块暂无可用来源全文，保留ID以供追溯。</p>')+'</div>').join('')+
      (filtered.length?'':'<p>当前条件没有匹配的原句，请调整搜索或表达性质。</p>')+
      '<div class="business-pagination"><button type="button" data-product-prev '+(state.page===1?'disabled':'')+'>上一页</button><span>第 '+state.page+' / '+pages+' 页</span><button type="button" data-product-next '+(state.page===pages?'disabled':'')+'>下一页</button></div>';
    container.querySelector('[data-product-prev]').onclick=()=>{state.page--;renderProductEvidence(topic);};
    container.querySelector('[data-product-next]').onclick=()=>{state.page++;renderProductEvidence(topic);};
  }
  renderIdeas=function(){
    if(productBrand!==selected){productBrand=selected;productStates.clear();}
    productScope.textContent='历史正式需求样本 · '+selected+'。按正式需求来源文档去重，非消费者人数；仅随报告内品牌按钮变化，不与补充摘录混算。';
    if(productError){byId('ideas').innerHTML='<p class="business-error">'+esc(productError)+'</p><button type="button" class="business-link" id="retryProductClues">重试加载</button>';byId('retryProductClues').onclick=loadProductClues;return;}
    byId('ideas').innerHTML=productPlans.map((p,index)=>{
      const members=productMatches(p.topic),count=productRows?uniqueDocs(members):null;
      if(!productStates.has(p.topic))productStates.set(p.topic,{page:1,query:'',kind:'all'});
      const state=productStates.get(p.topic);
      return '<article class="product-clue" data-product-topic="'+esc(p.topic)+'"><h4>'+esc(p.title)+'</h4><p class="source-count">相关来源文档数：<strong data-product-docs="'+(count===null?'':count)+'">'+(count===null?'加载中…':count+' 篇')+'</strong><br><small>原正式主题：'+esc(p.topic)+' · '+(productRows?members.length+'段原句':'正在核对来源')+'</small></p><p><strong>消费者主要反馈</strong><br>'+esc(p.feedback)+'</p><p><strong>建议进一步验证的措施</strong></p><ul>'+p.actions.map(a=>'<li>'+esc(a)+'</li>').join('')+'</ul><details class="product-evidence"><summary>查看相关原句</summary><div class="business-controls"><label>搜索原句或来源ID<input type="search" data-product-search="'+index+'" value="'+esc(state.query)+'" placeholder="关键词 / 文档ID / 原句ID"></label><label>表达性质<select data-product-kind="'+index+'"><option value="all">全部反馈与讨论</option><option value="request">含明确诉求措辞（规则提示）</option><option value="discussion">体验反馈 / 相关讨论</option></select></label></div><div id="productEvidence'+index+'"></div></details></article>';
    }).join('');
    productPlans.forEach((p,index)=>{
      const state=productStates.get(p.topic),search=doc.querySelector('[data-product-search="'+index+'"]'),kind=doc.querySelector('[data-product-kind="'+index+'"]');
      kind.value=state.kind;
      search.oninput=()=>{state.query=search.value;state.page=1;renderProductEvidence(p.topic);};
      kind.onchange=()=>{state.kind=kind.value;state.page=1;renderProductEvidence(p.topic);};
      renderProductEvidence(p.topic);
    });
  };
  async function loadProductClues(){
    productError='';renderIdeas();
    try{
      const response=await fetch('/api/needs/product-clues');if(!response.ok)throw Error('HTTP '+response.status);
      const data=await response.json();productRows=data.rows;renderIdeas();
    }catch(error){productRows=null;productError='相关原句加载失败，请重试。'+error.message;renderIdeas();}
  }
  const methodPanel=evidence.querySelector('.method');
  if(methodPanel){const details=doc.createElement('details');details.className='business-method';details.innerHTML='<summary>历史统计口径</summary>';methodPanel.before(details);details.appendChild(methodPanel);}

  // Preserve the original query controls inside an on-demand modal, with explicit brand filtering.
  const readerDialog=doc.createElement('dialog');readerDialog.id='needsEvidenceDialog';readerDialog.className='need-reader';readerDialog.setAttribute('aria-label','消费者原句与来源查询');
  readerDialog.innerHTML='<button type="button" class="reader-close">关闭原句查询 ×</button>';
  doc.body.appendChild(readerDialog);readerDialog.appendChild(quotePanel);

  // Auto-height iframe viewport is taller than the actual browser viewport. Keep the modal in the visible parent window.
  function positionReader(){const frame=window.frameElement,rect=frame?.getBoundingClientRect();const height=rect?parent.innerHeight:innerHeight;readerDialog.style.top=Math.max(16,(rect?-rect.top:0)+24)+'px';readerDialog.style.maxHeight=Math.max(180,height-64)+'px';}
  const nativeShowReader=readerDialog.showModal.bind(readerDialog);readerDialog.showModal=function(){positionReader();nativeShowReader();positionReader();readerDialog.scrollTop=0;};
  parent.addEventListener('scroll',()=>{if(readerDialog.open)positionReader();},{passive:true});parent.addEventListener('resize',()=>{if(readerDialog.open)positionReader();});

  readerDialog.querySelector('.reader-close').onclick=()=>readerDialog.close();
  readerDialog.addEventListener('click',event=>{if(event.target===readerDialog){const r=readerDialog.getBoundingClientRect();if(event.clientX<r.left||event.clientX>r.right||event.clientY<r.top||event.clientY>r.bottom)readerDialog.close();}});
  const readerBrandLabel=doc.createElement('label');readerBrandLabel.innerHTML='报告品牌（仅正式原句）<select id="readerBrand" aria-label="原句报告品牌">'+['全部品牌',...BRANDS].map(b=>'<option>'+esc(b)+'</option>').join('')+'</select>';controls.appendChild(readerBrandLabel);
  byId('readerBrand').onchange=()=>{const b=[...byId('brandSwitch').querySelectorAll('button')].find(x=>x.dataset.brand===byId('readerBrand').value);if(b)b.click();};
  const actionButton=doc.createElement('button');actionButton.className='business-link';actionButton.textContent='查询正式需求原句与来源';actionButton.onclick=()=>{if(!readerDialog.open)readerDialog.showModal();};evidence.querySelector('.cols').prepend(actionButton);

  loadProductClues();
  // Reuse every original chart renderer, replacing only the list presentation.
  renderEvidence=function(){page=1;repopulateTopics();renderQuotes();};
  const originalRender=render;
  render=function(){originalRender();renderPain();if(byId('readerBrand'))byId('readerBrand').value=selected;};
  function renderPain(){
    byId('brandPain').innerHTML=BRANDS.map(brand=>{
      const rs=ROWS.filter(r=>r.brand===brand&&(r.type==='痛点'||r.type==='未满足'));const top=topicStats(rs).slice(0,3);
      return '<article><h4>'+esc(brand)+'</h4><p class="business-muted">痛点/未满足摘录 '+rs.length+' 段，'+uniqueDocs(rs)+' 个来源文档</p>'+top.map(t=>'<p>'+esc(t.topic)+' · '+t.docs+' 篇</p>').join('')+'</article>';
    }).join('');
  }
  ['evidenceTopic','evidenceSource'].forEach(id=>byId(id).addEventListener('change',()=>{activeReaderClue=null;page=1;repopulateTopics();renderQuotes();}));
  byId('evidenceSearch').addEventListener('input',()=>{page=1;renderQuotes();});
  byId('prevEvidence').addEventListener('click',()=>{page=Math.max(1,page-1);renderQuotes();});
  byId('nextEvidence').addEventListener('click',()=>{page++;renderQuotes();});

  const mixedClueIds=new Set(['0','4','5','8','9','10','11','14','15']);
  // Explicit ID list backed by confirmed human comments; not inferred from names.
  const mixedControl=doc.createElement('label');mixedControl.className='clue-toggle';mixedControl.innerHTML='<input type="checkbox" id="showMixedClues"> 显示混杂待核查线索';
  byId('needClues').before(mixedControl);
  const clueDetail=doc.createElement('div');clueDetail.id='clueDetail';byId('needClues').after(clueDetail);

  // Curated DISPLAY subsets, each with explicit reviewed member IDs. No clustering or frozen assignments are modified.
  // Source-context notes are presentation-only; excerpt text and frozen membership stay unchanged.
  const evidenceContextNotes={
  "D0014-01": "来源讨论gelato甜品的搭配甜感，没有调整饮品糖度的表述。",
  "D0143-01": "来源明确写“也调糖了”，仅此原句可确认作者已经调整糖度。",
  "D0161-01": "来源说明所选为三分糖，未记录从其他档位降低糖度的过程。",
  "D0232-01": "本次选五分甜；“下次试试三分甜”是后续打算。",
  "D0266-01": "来源主品牌为霸王茶姬，但该段评价对象是麒麟大口茶；正文写少冰少糖，不应计作霸王对应产品的明确反馈。",
  "D0378-01": "正文说戒糖后个人耐受度降低，不是已证实产品糖含量或配方改变。",
  "D0434-01": "“没味道”未明确只指甜度，来源未给出具体产品。",
  "D0213-01": "原句评价对象是麻薯配料口感，未确认具体饮品。",
  "D0492-补01": "该句未说明饮用时间，不能统一归为晚间饮用。",
  "N0017": "消费者对咖啡因的解释属于个人猜测，未验证原因。",
  "N0043": "原句说明下午四点饮用，非晚间；心慌和失眠是个人自述。",
  "D0382-补01": "来源涉及冰淇淋饮品未配勺，仅有这一条，不能推广为普遍缺配件。"
};
  function contextNote(id){return evidenceContextNotes[id]?'<small class="business-muted">上下文提示：'+esc(evidenceContextNotes[id])+'</small>':'';}
  const directionConfig=[
    {key:'sweet-after-adjustment',topic:'13',label:'甜感偏强与搭配体验',ids:['D0143-01','D0161-01','D0232-01','D0266-01','D0014-01'],finding:'原句涉及选糖后的偏甜感受，也有甜品搭配时的偏甜反馈；并非都已调整糖度。',boundary:'涉及饮品与甜品，需分别理解；不能把“太甜”一律解释为减糖后仍甜。来源主品牌不等于所讨论产品品牌，不能推断实测糖含量。',action:'核对消费对象、已选糖度与上下文。'},
    {key:'sweet-opposites',topic:'3',label:'糖度选择与不同风味感受',ids:['D0170-01','D0187-01','D0378-01','D0434-01','D0235-01'],finding:'不同原句对所选糖度表达偏甜、偏淡或无味感受，涉及不同产品和个人偏好。',boundary:'偏甜与偏淡分开理解；“没味道”未必只指甜度。不是相同产品与档位的受控比较，也不能推断配方糖含量变化。',action:'区分甜感与整体风味，核对所选档位。'},
    {key:'old-products',topic:'2',label:'旧品回归与供应可得性',ids:['D0096-01','D0308-01','D0333-01','D0416-01','D0535-01'],finding:'部分原句直接询问回归时间，也有仅陈述产品历史的讨论。',boundary:'怀念、下架陈述与明确回归请求不同，不把全部相关讨论计为购买意愿。',action:'区分历史陈述、怀念与明确回归表达。'},
    {key:'texture',topic:'6',label:'碎渣与糊嘴等质地体验',ids:['D0135-01','D0213-01','D0262-01','D0366-补01'],finding:'原句具体描述碎沫、渣感、絮状或糊嘴体验。',boundary:'包含饮品及麻薯等配料的主观口感；不能据此认定异物、变质、卫生不合格或制作错误。',action:'核对饮品或配料及具体质地描述。'},
    {key:'ice-execution',topic:'8',label:'少冰选择与实际冰量',ids:['D0160-01','D0363-01'],finding:'这两条审阅原句提到选择少冰后仍觉得冰多。',boundary:'是混杂组中明确提及冰量的子集；实际冰量为消费者感受，尚未核验订单与制作执行。',action:'核对原订单选项及冰量描述。'},
    {key:'odor',topic:'12',label:'主观异味体验',ids:['D0149-01','D0156-01','D0175-01','D0258-01','D0383-01'],finding:'原句描述怪味、臭味或饮后口气等主观感受。',boundary:'不能从比喻推断食品变质、卫生问题或同一原因。',action:'核对产品与异味描述，不推断共同原因。'},
    {key:'value',topic:'0',label:'优惠可得性与价格感受',ids:['D0032-01','D0034-01'],finding:'审阅原句分别提到优惠券减少与产品价格偏高。',boundary:'仅展示价格相关两条；原组还包含包装和口味，不把全组计作价格需求；现有证据不单独支持加料价格结论。',action:'核对优惠情境与价格对应的产品。'},
    {key:'evening',topic:'7',label:'饮用后睡眠与心慌自述',ids:['D0458-01','D0485-01','D0492-补01','N0017','N0043'],finding:'部分消费者自述饮用后难入睡或心慌，也有明确表示不确定是否相关。',boundary:'有下午饮用，也有未说明时间的原句，不能统一称为晚间饮用。先后不等于因果，消费者的原因猜测不等于已验证结论。',action:'核对饮用时间及自述中的不确定性。'},
    {key:'spoon-single',topic:'8',label:'饮用配套：配勺待补充',ids:['D0382-补01'],finding:'目前只有一条冰淇淋未配勺的相关证据。',boundary:'单条线索待补充，不能独立升级为普遍需求或新正式类别。',action:''}
  ];
  // Complete-group display clarification only. Human review records remain verbatim below.
  const reviewedDisplayNotes={
    '7':{label:'饮后体验与其他消费讨论',boundary:'已有审阅关注睡眠与心慌自述；完整成员另含等待、价格等讨论，且部分为下午饮用或时间不明，不能把整组解释成晚间饮用问题。'},
    '13':{boundary:'完整成员涉及饮品及甜品的偏甜体验，并非都已调整糖度；不能从来源主品牌推断每句所讨论产品的品牌。'}
  };
  let activeClueKey='';
  byId('showMixedClues').parentElement.lastChild.textContent=' 显示其余已审阅线索（含混杂待核查）';
  byId('showMixedClues').onchange=renderClues;
  function renderClues(){
    const curated=directionConfig.map(config=>{const source=supplementalTopics.find(t=>t.id===config.topic);if(!source)return null;const members=source.members.filter(r=>config.ids.includes(r.id)).sort((a,b)=>config.ids.indexOf(a.id)-config.ids.indexOf(b.id));return {...source,key:config.key,label:config.label,members,config};}).filter(t=>t&&t.members.length);
    const raw=byId('showMixedClues').checked?supplementalTopics.filter(t=>t.members.length).map(t=>({...t,label:reviewedDisplayNotes[t.id]?.label||t.label,displayBoundary:reviewedDisplayNotes[t.id]?.boundary,key:'reviewed:'+t.key,config:null})):[];
    const list=[...curated,...raw];if(!list.some(t=>t.key===activeClueKey))activeClueKey=list[0]?.key||'';
    const max=Math.max(1,...list.map(t=>uniqueDocs(t.members)));
    byId('needClues').innerHTML=list.map((t,index)=>'<button type="button" class="clue-row" data-clue="'+index+'" data-clue-key="'+esc(t.key)+'" aria-pressed="'+String(activeClueKey===t.key)+'" title="'+esc(t.members[0].sentence)+'"><span class="clue-name">'+esc(t.label)+'</span><span class="clue-bar"><i style="width:'+uniqueDocs(t.members)/max*100+'%"></i></span><span>'+uniqueDocs(t.members)+' 篇</span></button>').join('')||'<p>当前筛选暂无这些原句；可调整顶部条件或查看其余线索。</p>';
    function show(item){
      if(!item){clueDetail.innerHTML='<p>请选择有证据的需求线索。</p>';return;}
      activeClueKey=item.key;byId('needClues').querySelectorAll('[data-clue]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.clueKey===item.key)));
      const mixed=!item.config&&(mixedClueIds.has(item.id)||item.id==='1'),boundary=item.config?.boundary||item.displayBoundary||(mixed?'混杂待核查：成员包含不同语义方向，不能将整组解释成单一需求或统一改进方向。':'已审阅的探索性线索，不能视为新增正式主题或已验证的未满足需求。');
      clueDetail.dataset.activeClue=item.key;
      clueDetail.innerHTML='<h4>'+esc(item.label)+'</h4><small>当前筛选证据：'+item.members.length+'段 / '+uniqueDocs(item.members)+'篇来源文档'+(item.config?' · 明确原句子集':' · 已审阅线索完整成员')+'</small><p>'+esc(item.config?.finding||'该线索需结合原句逐条理解，不据组名推断共同原因。')+'</p>'+item.members.slice(0,2).map(r=>'<blockquote data-clue-evidence="'+esc(r.id)+'">'+esc(r.sentence)+'<small>来源文档主品牌：'+esc(r.brand)+' · 来源 '+esc(r.doc)+'</small>'+contextNote(r.id)+'</blockquote>').join('')+'<p class="clue-boundary">'+esc(boundary)+'</p>'+(item.config?.action?'<p><strong>后续核查</strong> · '+esc(item.config.action)+'</p>':'<p class="business-muted">暂无统一改进方向，仅保留线索。</p>')+(item.comment?'<details><summary>查看已有审阅意见</summary><p>'+esc(item.comment)+'</p></details>':'')+'<button type="button" class="business-link" id="readClueEvidence">查看全部相关原句</button>';
      byId('readClueEvidence').onclick=()=>{byId('evidenceSource').value='supplement';byId('evidenceSearch').value='';page=1;repopulateTopics();byId('evidenceTopic').value='';activeReaderClue=new Set(item.members.map(r=>r.id));renderQuotes();if(!readerDialog.open)readerDialog.showModal();};
    }
    byId('needClues').querySelectorAll('[data-clue]').forEach(button=>button.onclick=()=>show(list[Number(button.dataset.clue)]));show(list.find(t=>t.key===activeClueKey));
  }
  let requestNo=0,lastFilters='';
  async function loadSupplement(filters){
    const signature=JSON.stringify(filters);if(signature===lastFilters)return;lastFilters=signature;const number=++requestNo;
    scopeNote.textContent='正在按当前全局筛选更新细分需求线索…';
    try{
      const response=await fetch('/api/needs/evidence',{method:'POST',headers:{'Content-Type':'application/json'},body:signature});if(!response.ok)throw Error('HTTP '+response.status);
      const data=await response.json();if(number!==requestNo)return;
      supplementalDocs=new Map(data.rows.map(r=>[r.doc_id,r]));
      supplemental=data.rows.map(r=>({id:r.sentence_id,doc:r.doc_id,brand:r.doc_primary_brand,month:r.date,topic:r.legacy_topic_label,type:r.legacy_need_type,sentence:r.raw_excerpt}));
      const indexed=new Map(supplemental.map(r=>[r.id,r]));
      supplementalTopics=data.topics.filter(t=>t.trial==='bertopic_m8_s42_zh'&&t.model_topic_id!=='-1').map(t=>({id:String(t.model_topic_id),key:t.model_topic_key,comment:t.human_comment,label:t.display_label,members:data.rows.filter(r=>r.topic_keys.includes(t.model_topic_key)).map(r=>indexed.get(r.sentence_id))}));
      scopeNote.textContent='补充探索样本 · 随全局筛选变化。当前范围（'+data.scope.brands.join('、')+'）：'+data.scope.selected_excerpts+' 段摘录、'+data.scope.selected_docs+' 篇来源文档。已与统一来源数据核对，可查看原句及来源信息。';
      activeReaderClue=null;renderClues();page=1;repopulateTopics();renderQuotes();
    }catch(error){if(number!==requestNo)return;lastFilters='';supplemental=[];supplementalTopics=[];supplementalDocs.clear();scopeNote.textContent='细分线索加载失败，请刷新重试：'+error.message;scopeNote.classList.add('business-error');activeReaderClue=null;renderClues();page=1;repopulateTopics();renderQuotes();}
  }
  window.addEventListener('message',event=>{
    if(event.source!==parent||event.origin!==location.origin||event.data?.type!=='needs-business-filters')return;
    loadSupplement(event.data.filters);
  });
  render();parent.postMessage({type:'needs-business-ready'},location.origin);
})();
`;
