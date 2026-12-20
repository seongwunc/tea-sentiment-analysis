import React, {useEffect,useMemo,useRef} from 'react';
import {createPortal} from 'react-dom';
import {Download,FileText,X} from 'lucide-react';
import {BriefEvent,BriefSnapshot,briefFilename,buildBriefHtml,buildBriefMarkdown} from './eventBriefReport';

function download(name:string,body:string,mime:string){
 const url=URL.createObjectURL(new Blob([body],{type:mime}));
 const a=document.createElement('a');a.href=url;a.download=name;
 document.body.appendChild(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1500);
}
export function EventBriefModal({event,snapshot,onClose}:{event:BriefEvent;snapshot:BriefSnapshot;onClose:()=>void}){
 const close=useRef<HTMLButtonElement>(null);
 const callback=useRef(onClose);callback.current=onClose;
 const html=useMemo(()=>buildBriefHtml(event,snapshot),[event,snapshot]);
 const markdown=useMemo(()=>buildBriefMarkdown(event,snapshot),[event,snapshot]);
 const file=briefFilename(event);
 useEffect(()=>{
  const previous=document.activeElement as HTMLElement|null;
  const previousOverflow=document.body.style.overflow;
  document.body.style.overflow='hidden';
  close.current?.focus();
  const key=(e:KeyboardEvent)=>{if(e.key==='Escape')callback.current()};
  window.addEventListener('keydown',key);
  return()=>{window.removeEventListener('keydown',key);document.body.style.overflow=previousOverflow;previous?.focus()};
 },[]);
 return createPortal(
  <div className="modal-backdrop evt-brief-backdrop" onClick={onClose}>
   <div className="modal-panel evt-brief-panel" role="dialog" aria-modal="true" aria-labelledby="evt-brief-title" onClick={e=>e.stopPropagation()}>
    <div className="modal-header evt-brief-header">
     <div className="evt-brief-title"><FileText size={19}/><div><h3 id="evt-brief-title">事件简报预览</h3><small>{event.brand} · {event.type}</small></div></div>
     <div className="evt-brief-actions">
      <button className="btn btn-primary" onClick={()=>download(file+'.html',html,'text/html;charset=utf-8')}><Download size={15}/> 下载排版报告</button>
      <button className="btn btn-ghost" onClick={()=>download(file+'.md',markdown,'text/markdown;charset=utf-8')}><Download size={14}/> Markdown</button>
      <button ref={close} className="btn btn-sm btn-ghost" aria-label="关闭事件简报" onClick={onClose}><X size={19}/></button>
     </div>
    </div>
    <p className="evt-brief-hint">排版报告为独立 HTML 文件，打开即可查看，也可使用浏览器打印或另存为 PDF。</p>
    <iframe className="evt-brief-frame" title="舆情事件简报正文" sandbox="allow-popups allow-popups-to-escape-sandbox" srcDoc={html}/>
   </div>
  </div>,document.body
 );
}
