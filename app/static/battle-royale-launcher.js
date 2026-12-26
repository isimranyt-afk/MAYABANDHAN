(()=>{ 
  const button=document.getElementById('mayaGamesButton');
  if(!button||button.dataset.embeddedRoyaleBound==='1')return;
  button.dataset.embeddedRoyaleBound='1';
  let overlay=null,frame=null,previousOverflow='',historyEntry=false;
  const close=()=>{
    if(!overlay)return;
    if(frame){frame.src='about:blank';frame=null;}
    overlay.remove();overlay=null;
    document.body.style.overflow=previousOverflow;
    if(historyEntry){historyEntry=false;history.back();}
    button.focus({preventScroll:true});
  };
  const open=()=>{
    if(overlay)return;
    previousOverflow=document.body.style.overflow;
    document.body.style.overflow='hidden';
    overlay=document.createElement('section');
    overlay.id='mayaRoyaleInApp';
    overlay.setAttribute('role','dialog');
    overlay.setAttribute('aria-modal','true');
    overlay.setAttribute('aria-label','MAYABANDHAN ROYALE game');
    overlay.innerHTML='<header class="maya-royale-appbar"><button type="button" class="maya-royale-back" aria-label="Back to MAYABANDHAN">‹</button><strong>MAYABANDHAN <span>ROYALE</span></strong><span class="maya-royale-appbar-tag">IN APP</span></header><div class="maya-royale-frame-wrap"><iframe title="MAYABANDHAN ROYALE" allow="autoplay; gamepad; accelerometer; gyroscope; fullscreen; pointer-lock" referrerpolicy="same-origin" src="/static/battle-royale.html"></iframe></div>';
    const style=document.createElement('style');
    style.textContent='#mayaRoyaleInApp{position:fixed;inset:0;z-index:2147483000;display:flex;flex-direction:column;background:#080d14;color:#fff;padding-top:env(safe-area-inset-top);padding-bottom:env(safe-area-inset-bottom)}#mayaRoyaleInApp .maya-royale-appbar{height:48px;min-height:48px;display:flex;align-items:center;gap:12px;padding:0 12px;background:#160d27;border-bottom:1px solid #ffffff24;font:700 14px system-ui,sans-serif}#mayaRoyaleInApp .maya-royale-appbar strong{flex:1;text-align:center;letter-spacing:.5px}#mayaRoyaleInApp .maya-royale-appbar strong span{color:#f0a5d9}#mayaRoyaleInApp .maya-royale-back{width:40px;height:40px;border:0;border-radius:10px;background:#ffffff16;color:#fff;font-size:30px;line-height:1}#mayaRoyaleInApp .maya-royale-appbar-tag{font-size:10px;color:#b8e8c7;border:1px solid #b8e8c755;border-radius:20px;padding:4px 7px}#mayaRoyaleInApp .maya-royale-frame-wrap{flex:1;min-height:0;overflow:hidden}#mayaRoyaleInApp iframe{display:block;width:100%;height:100%;border:0;background:#101a22;overscroll-behavior:contain}';
    overlay.appendChild(style);
    document.body.appendChild(overlay);
    frame=overlay.querySelector('iframe');
    overlay.querySelector('.maya-royale-back').addEventListener('click',close);
    frame.addEventListener('load',()=>{
      try{
        const doc=frame.contentDocument;
        ['back','exit'].forEach(id=>{const control=doc&&doc.getElementById(id);if(control)control.addEventListener('click',event=>{event.preventDefault();event.stopImmediatePropagation();close();},true);});
      }catch(_){}
    });
    history.pushState({mayaRoyaleInApp:true},'','#maya-royale');
    historyEntry=true;
    overlay.querySelector('.maya-royale-back').focus();
  };
  window.addEventListener('popstate',()=>{
    if(overlay){historyEntry=false;if(frame){frame.src='about:blank';frame=null;}overlay.remove();overlay=null;document.body.style.overflow=previousOverflow;}
  });
  document.addEventListener('keydown',event=>{if(event.key==='Escape'&&overlay)close();});
  button.addEventListener('click',event=>{event.preventDefault();open();});
})();