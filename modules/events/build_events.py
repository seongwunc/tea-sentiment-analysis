"""Rebuild the offline event snapshot from the existing corpus and optional supplemental CSVs."""
import argparse, csv, json, re, hashlib, math
from collections import Counter, defaultdict
from datetime import date, timedelta, datetime, timezone
from pathlib import Path
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
HERE=Path(__file__).resolve().parent
STOP={'蹲','回','1','2','3','哈哈','哈哈哈','哈哈哈哈','是的','对啊','对','什么','来了','打卡','收藏','马住','码住','求链接','链接','同问','+1','dd','dddd','ddddd','111','222'}
def read(p): return pd.read_csv(p,dtype=str,keep_default_na=False,encoding='utf-8-sig')
def clean(t):
    t=re.sub(r'https?://\S+|www\.\S+|<br\s*/?>|#[^#\n]{1,40}#|#[^\s#]{1,40}|@[\w一-鿿\-]+',' ',str(t))
    t=re.sub(r'[\U0001F000-\U0001FAFF\u2600-\u27BF\u2190-\u21FF\u2B00-\u2BFF\uFE0F\u200D\u20E3]+',' ',t)
    return re.sub(r'\s+',' ',t.replace('#',' ').replace('\u200b','')).strip()
def valid(t): return len(t)>=2 and bool(re.search(r'[\u4e00-\u9fffA-Za-z]',t)) and t not in STOP
def safe(t):
    t=re.sub(r'(?<!\d)1[3-9]\d{9}(?!\d)|[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}|@[\w一-鿿\-]+','[已隐去]',str(t))
    t=re.sub(r'https?://\S+|www\.\S+','[链接]',t)
    return re.sub(r'\s+',' ',t).strip()[:220]
def ident(s): return hashlib.sha256(s.encode()).hexdigest()[:12]
def parse_date(t):
    try: return date.fromisoformat(str(t)[:10]).isoformat()
    except ValueError: return ''
def num(t):
    try: return max(0,int(float(t)))
    except (ValueError,TypeError,OverflowError): return 0
def as_row(d,kind,source):
    if source=='原库':
        txt=(d['title']+' '+d['text_clean']).strip() if kind=='note' else d['text_clean']
        return dict(id=d['source_id'],note=d['note_id'],date=parse_date(d['date']),own=d['time_source']=='own',text=txt,raw=d['text_raw'],title=d['title'],tags=d['tags'],like=num(d['likes']),kind=kind,source=source,valid=d['is_low_info']!='1' and d['is_dup_text']!='1')
    txt=(d.get('title','')+' '+d.get('desc','')).strip() if kind=='note' else d.get('content','')
    return dict(id=d['note_id'] if kind=='note' else d['comment_id'],note=d['note_id'],date=parse_date(d['publish_time_str'] if kind=='note' else d['create_time_str']),own=True,text=clean(txt),raw=txt,title=d.get('title',''),tags=d.get('tags',''),like=num(d.get('likes','')),kind=kind,source=source,valid=True)

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--documents',type=Path,default=HERE.parents[1]/'dataset/processed/documents.csv')
    ap.add_argument('--labels',type=Path,default=HERE.parents[1]/'modules/voice/experiment/labels_v2.csv')
    ap.add_argument('--supplements',type=Path,default=HERE/'input/supplements')
    ap.add_argument('--output',type=Path,default=HERE/'output')
    args=ap.parse_args()
    docs=read(args.documents); labels=read(args.labels)
    # Same hyperparameters and labeled training corpus as the current comment-upload model.
    v=TfidfVectorizer(analyzer='char',ngram_range=(1,3),min_df=2,max_features=100000,sublinear_tf=True)
    X=v.fit_transform(labels.text)
    m=LogisticRegression(C=2.0,max_iter=3000,class_weight='balanced').fit(X,labels.sentiment_gold)
    gold=set(labels.doc_id.str.replace(r'^[cn]_','',regex=True)) if 'doc_id' in labels else set()
    seeds=read(HERE/'input/seeds.csv'); candidates=read(HERE/'input/candidates.csv')
    evidence=json.loads((HERE/'input/evidence.json').read_text())
    overrides=json.loads((HERE/'input/review.json').read_text())
    out=[]
    for _,c in candidates.iterrows():
        eid=c.event_id
        if c['优先级']!='优先' or eid not in evidence: continue
        ev=evidence[eid]; start,end=c['初筛开始'],c['初筛结束']; anchor=c['参考节点日期']
        rx=re.compile(c['关键词正则'],re.I)
        topicrx={k:re.compile(p,re.I) for k,p in ev['topics'].items()}
        ids=set(seeds.loc[seeds.event_id.eq(eid),'笔记原始ID'])
        folder=args.supplements/eid
        extra=[]
        if folder.exists():
            for filename,kind in [('notes.csv','note'),('comments.csv','comment')]:
                if (folder/filename).is_file():
                    extra.extend(as_row(d,kind,'定向补采') for d in read(folder/filename).to_dict('records'))
        ids.update(r['note'] for r in extra if r['note'])
        raw=[as_row(d,k,'原库') for d in docs[docs.note_id.isin(ids)].to_dict('records') for k in [d['doc_type']] if k in ('note','comment')]
        raw.extend(extra)
        raw_n=len(raw); uniq={}
        for r in raw:
            if not r['id']:continue
            key=(r['kind'],r['id'])
            if key not in uniq or (r['source']=='定向补采' and r['text']): uniq[key]=r
        note_status={}; exclusions=Counter(); samples=[]
        ov=overrides.get(eid,{})
        for r in uniq.values():
            if r['kind']!='note':continue
            if not r['own'] or not start<=r['date']<=end: exclusions['窗外或无独立日期笔记']+=1;continue
            full=r['raw']+' '+r['title']+' '+r['tags']
            if r['id'] in ov: status=ov[r['id']]
            elif rx.search(full):status='direct'
            else:status='context'
            note_status[r['id']]=status
            if status=='exclude':exclusions['排除笔记']+=1;continue
            samples.append(r|{'relevance':status,'topics':[]})
        notes={r['id']:r for r in samples}
        for r in uniq.values():
            if r['kind']!='comment':continue
            par=note_status.get(r['note'])
            if not r['own'] or not start<=r['date']<=end:exclusions['窗外或无独立日期评论']+=1;continue
            if not valid(r['text']) or not r['valid']:exclusions['低信息或原库重复评论']+=1;continue
            if par not in ('direct','context'): exclusions['非相关或无匹配笔记评论']+=1;continue
            # Avoid mixing September labor incident with June food incident.
            if eid=='alt-food-202606' and re.search(r'爷爷奶奶|劳动仲裁|威胁员工|上门找.*老人',r['text']): exclusions['疑似其他事件评论']+=1;continue
            topics=[k for k,p in topicrx.items() if p.search(r['text'])]
            direct=bool(rx.search(r['text']) or topics)
            if par=='context' and not direct:exclusions['上下文不足评论']+=1;continue
            samples.append(r|{'relevance':'direct' if direct else 'context','topics':topics})
        comments=[r for r in samples if r['kind']=='comment']
        if comments:
            x=v.transform([clean(r['text']) for r in comments]); probs=m.predict_proba(x); pred=m.predict(x)
            for r,p,pr in zip(comments,pred,probs):
                r.update(sentiment=p,confidence=round(float(max(pr)),3),trainingOverlap=r['id'] in gold)
        # Explicit event windows; absent dates are null to avoid fake zero traffic. Counts are sampled, not total platform volumes.
        days=[]; day=date.fromisoformat(start); last=date.fromisoformat(end)
        while day<=last:
            dt=day.isoformat(); cc=[r for r in comments if r['date']==dt]; nn=[r for r in notes.values() if r['date']==dt]
            days.append({'date':dt,'offset':(day-date.fromisoformat(anchor)).days,'notes':len(nn) if nn or cc else None,'comments':len(cc) if cc or nn else None,'negative':sum(r['sentiment']=='neg' for r in cc),'positive':sum(r['sentiment']=='pos' for r in cc),'neutral':sum(r['sentiment']=='neu' for r in cc)})
            day+=timedelta(days=1)
        for r in comments:
            r['sample']={'id':ident(r['id']),'date':r['date'],'source':r['source'],'note':ident(r['note']),'noteTitle':safe(notes[r['note']]['title'] or notes[r['note']]['raw']),'text':safe(r['raw'] or r['text']),'sentiment':r['sentiment'],'confidence':r['confidence'],'relevance':r['relevance'],'topics':r['topics'],'likes':r['like'],'trainingOverlap':r['trainingOverlap']}
        n=len(comments); sentiment=Counter(r['sentiment'] for r in comments)
        # A quantitative comparison uses each event's own sample denominator.
        out.append({'id':eid,'brand':c['品牌'],'title':c['候选事件'],'type':c['事件类型'],'anchor':anchor,'start':start,'end':end,'note':c['口径与注意事项'],'status':'定向补采' if folder.exists() else '原库初筛','description':ev['description'],'timeline':ev['timeline'],'impact':ev['impact'],'metrics':ev.get('metrics',[]),'gap':ev.get('gap',''),'action':ev['action'],'topics':[{ 'name':k,'count':sum(k in r['topics'] for r in comments)} for k in topicrx],'days':days,'notes':len(notes),'comments':n,'sentiment':dict(sentiment),'direct':sum(r['relevance']=='direct' for r in comments),'context':sum(r['relevance']=='context' for r in comments),'lowConfidence':sum(r['confidence']<.5 for r in comments),'trainingOverlap':sum(r['trainingOverlap'] for r in comments),'sourceCounts':dict(Counter(r['source'] for r in comments)),'rawCount':raw_n,'deduplicatedCount':raw_n-len(uniq),'excluded':dict(exclusions),'samples':[r['sample'] for r in sorted(comments,key=lambda a:(-a['like'],a['date'],a['id']))]})
    payload={'asOf':datetime.now(timezone(timedelta(hours=8))).date().isoformat(),'model':{'name':'字符 TF-IDF + Logistic Regression','labelCount':len(labels),'labelVersion':hashlib.sha256(args.labels.read_bytes()).hexdigest()[:12],'threshold':0.5},'events':out}
    args.output.mkdir(parents=True,exist_ok=True)
    js=json.dumps(payload,ensure_ascii=False,separators=(',',':'))
    (args.output/'events.json').write_text(js,encoding='utf-8')
    template=(HERE/'dashboard.template.html').read_text(encoding='utf-8')
    (args.output/'dashboard.html').write_text(template.replace('__EVENT_SNAPSHOT__',js.replace('<','\\u003c').replace('>','\\u003e').replace('&','\\u0026')),encoding='utf-8')
    for e in out:print(e['id'],e['notes'],e['comments'],e['sourceCounts'],e['deduplicatedCount'],e['excluded'])
if __name__=='__main__':main()
