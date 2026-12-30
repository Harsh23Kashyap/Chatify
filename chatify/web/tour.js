/* Shared local walkthrough. It never edits settings or contacts a model. */
(() => {
  'use strict';
  const node=(tag,cls,text)=>{const n=document.createElement(tag);if(cls)n.className=cls;if(text)n.textContent=text;return n;};
  const stored=k=>{try{return localStorage.getItem(k)}catch{return null}};
  const mark=k=>{try{localStorage.setItem(k,'1')}catch{}};
  async function show({key,title,steps,replay=false,onClose}) {
    if(!replay){try{const r=await fetch("/api/guide-seen"),d=await r.json();if(d[key])return}catch{}}
    if(document.querySelector('.cc-tour')||(!replay&&stored(key)))return;
    if(key==='cc_tour'){try{const r=await fetch('/api/config'),cfg=await r.json();if(cfg.configuration_readonly)steps=steps.map(s=>s.title==='Build or configure an app'?{...s,title:'Run your own app',text:'This shared demo offers public chat. Shared configuration, app building and imports are read-only. Run locally explains how to build on your own machine.',target:'a[href$="/run-locally.html"]',alt:'#navToggle'}:s)}catch{}}
    mark(key);fetch('/api/guide-seen',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({key})}).catch(()=>{});
    const before=document.activeElement,scroll=window.scrollY;
    const originalSettingsMode=key==='cc_cfg_tour_v1'?(document.body.classList.contains('simple')?'simple':'advanced'):null;
    const dialog=node('dialog','cc-tour');dialog.setAttribute('aria-label',title);
    const glow=node('div','cc-tour-focus');glow.setAttribute('aria-hidden','true');document.body.append(glow);
    let i=0,target=null;
    const motion=()=>!matchMedia('(prefers-reduced-motion: reduce)').matches;
    function locate(){
      if(!target){glow.hidden=true;dialog.dataset.edge='none';dialog.style.left='16px';dialog.style.top='16px';return}
      const r=target.getBoundingClientRect(),top=Math.max(8,r.top),bottom=Math.min(innerHeight-8,r.bottom),left=Math.max(8,r.left),right=Math.min(innerWidth-8,r.right);
      glow.hidden=bottom<=top||right<=left;Object.assign(glow.style,{top:top+'px',left:left+'px',width:Math.max(0,right-left)+'px',height:Math.min(Math.max(0,bottom-top),240)+'px'});
      const w=dialog.offsetWidth,h=dialog.offsetHeight,gap=20,pad=16;let x,y,edge;
      if(innerWidth>760 && innerWidth-r.right>=w+gap+pad){x=r.right+gap;y=Math.max(pad,Math.min(innerHeight-h-pad,r.top+6));edge='left'}
      else if(innerWidth>760 && r.left>=w+gap+pad){x=r.left-w-gap;y=Math.max(pad,Math.min(innerHeight-h-pad,r.top+6));edge='right'}
      else if(innerHeight-r.bottom>=h+gap+pad){x=Math.max(pad,Math.min(innerWidth-w-pad,r.left));y=r.bottom+gap;edge='top'}
      else if(r.top>=h+gap+pad){x=Math.max(pad,Math.min(innerWidth-w-pad,r.left));y=r.top-h-gap;edge='bottom'}
      else{x=r.left+r.width/2<innerWidth/2?Math.max(pad,innerWidth-w-pad):pad;y=Math.max(pad,innerHeight-h-pad);edge='top'}
      dialog.dataset.edge=edge;Object.assign(dialog.style,{left:x+'px',top:y+'px',bottom:'auto',right:'auto'});
      // On a narrow or short window the card has to sit inside the target's own
      // area. Shorten the highlight to the band the card leaves free instead of
      // drawing it underneath the card, so the target stays visible beside it.
      if(!glow.hidden){
        const gTop=top,gBottom=Math.min(bottom,top+240),cardTop=y,cardBottom=y+h;
        let a=gTop,b=gBottom;
        if(cardBottom>a&&cardTop<b){
          if(cardTop-gTop>=48)b=cardTop-8;
          else if(gBottom-cardBottom>=48)a=cardBottom+8;
          else b=Math.min(gBottom,gTop+48);
        }
        glow.style.top=a+'px';glow.style.height=Math.max(0,b-a)+'px';
      }
    }
    function end(){mark(key);if(originalSettingsMode)window.CCSettingsSetMode?.(originalSettingsMode);dialog.close();dialog.remove();glow.remove();window.removeEventListener('resize',locate);window.removeEventListener('scroll',locate);window.scrollTo({top:scroll,behavior:'instant'});const returnTarget=before?.isConnected&&before.getClientRects().length?before:document.querySelector('.product-nav-toggle');if(returnTarget?.getClientRects().length)returnTarget.focus({preventScroll:true});onClose?.();}
    function draw(){
      const s=steps[i];if(s.view)window.CCSettingsTop?.set(s.view,false);if(s.section)window.CCSettingsFind?.openSection(s.section);if(!s.view&&window.CCSettingsTop&&s.target){if(s.target==='.app-builder-open')window.CCSettingsTop.set('builder',false);else if(['#settingsNavTop','#menu','#cfgmode'].includes(s.target))window.CCSettingsTop.set('manual',false)}const visible=el=>!!el&&!!el.getClientRects().length&&getComputedStyle(el).display!=='none'&&getComputedStyle(el).visibility!=='hidden';
      const resolve=el=>{if(el&&el.classList&&el.classList.contains('cs-native'))return el.closest('.cs')?.querySelector('.cs-btn')||el;return el};
      target=resolve(document.querySelector(s.target||''));
      if(s.target==='#thread'){const cite=document.querySelector('#thread .cite');if(visible(cite))target=cite}
      if(!visible(target)&&s.alt)target=resolve(document.querySelector(s.alt));
      if(!visible(target))target=document.querySelector('#settingsNavTop')||document.querySelector('#cfgmode');
      if(!visible(target))target=null;
      target?.scrollIntoView({block:'start',behavior:'instant'});
      const header=node('header','cc-tour-head'),count=node('span','cc-tour-count',`${i+1} / ${steps.length}`),skip=node('button','cc-tour-skip','Skip');skip.type='button';skip.onclick=end;
      header.append(node('span','cc-tour-label',title),count,skip);
      const content=node('div','cc-tour-content');const h=node('h2','',s.title);h.id='cc-tour-title';dialog.setAttribute('aria-labelledby',h.id);content.append(h,node('p','',s.text));
      const progress=node('div','cc-tour-progress');progress.setAttribute('aria-label',`Step ${i+1} of ${steps.length}`);steps.forEach((_,j)=>progress.append(node('i',j<=i?'done':'')));
      const footer=node('footer','cc-tour-actions'),back=node('button','cc-tour-back','Back'),next=node('button','cc-tour-next',i===steps.length-1?'Done':'Next');back.type=next.type='button';back.disabled=i===0;back.onclick=()=>{i--;draw()};next.onclick=()=>{if(i===steps.length-1)end();else{i++;draw()}};footer.append(back,next);
      dialog.replaceChildren(header,content,progress,footer);locate();requestAnimationFrame(locate);
      if(motion())dialog.animate([{opacity:0},{opacity:1}],{duration:160,easing:'ease-out'});
      next.focus({preventScroll:true});
    }
    dialog.addEventListener('cancel',e=>{e.preventDefault();end()});
    dialog.addEventListener('keydown',e=>{if(e.key==='Escape'){e.preventDefault();e.stopPropagation();end()}else if(e.key==='ArrowRight'){e.preventDefault();dialog.querySelector('.cc-tour-next').click()}else if(e.key==='ArrowLeft'&&i){e.preventDefault();i--;draw()}});
    window.addEventListener('resize',locate);window.addEventListener('scroll',locate,{passive:true});document.body.append(dialog);dialog.show();draw();
  }
  const configSteps=[{"title": "Describe your app", "text": "Say who the app is for, what it should answer and which evidence it should use. This box prepares a brief without calling a model.", "target": "#cfgIdea", "view": "builder"}, {"title": "Open Build with AI", "text": "Use a configured provider to draft the app. Generating the setup can use model budget. Nothing is saved until you confirm.", "target": ".app-builder-open", "view": "builder"}, {"title": "Review the draft", "text": "Inspect settings, sources, prompts and code drafts. Validate locally, make corrections and review before saving. Local validation is not a safety or live-service test.", "target": ".app-builder-open", "view": "builder"}, {"title": "Use manual settings instead", "text": "Change individual controls here. Returning to Build with AI keeps your unsaved manual values.", "target": "#cfgtop [data-t=manual]", "view": "builder"}, {"title": "Choose a settings group", "text": "Workspace loads and shares apps. Answers controls models and sources. Appearance changes the chat. Maintenance handles freshness and limits.", "target": "#settingsNavTop", "view": "manual"}, {"title": "Connect a provider", "text": "In Answers, choose a provider. Hosted providers usually need a key. Ollama needs a local server. Demo needs no key and does not use a real model.", "target": "#sec-model", "view": "manual", "section": "sec-model"}, {"title": "Choose and test a model", "text": "Save a key when needed, refresh the model list and choose a model. Test connection sends a small request that may use provider budget.", "target": "#sec-model", "view": "manual", "section": "sec-model"}, {"title": "Check your evidence", "text": "Configured app sources and optional web search are separate. Turning web search off does not remove the app\u2019s other sources.", "target": "#sec-search", "view": "manual", "section": "sec-search"}, {"title": "Shape the answer instructions", "text": "The Prompts section controls answer behavior and optional pipeline checks. Keep evidence rules clear and review model-generated drafts before saving.", "target": "#sec-prompts", "view": "manual", "section": "sec-prompts"}, {"title": "Make the chat yours", "text": "Change colors, fonts, layout and motion under Appearance. The sample preview does not call a model or verify sources.", "target": "#settingsNavTop", "view": "manual"}, {"title": "Set local usage limits", "text": "Set daily question and model-call limits. Local counts are not provider billing. Dollar caps require verified billing or block covered paid calls.", "target": "#sec-budget", "view": "manual", "section": "sec-budget"}, {"title": "Load or share an app", "text": "Review imported ZIP or YAML files and code before loading a separate workspace. Exports exclude keys, accounts and chats by default.", "target": "#sec-portable", "view": "manual", "section": "sec-portable"}, {"title": "Find a setting or ask for help", "text": "Local search is free. Ask AI sends your question to the selected model and may use provider budget. It gives guidance but cannot change settings.", "target": ".settings-search", "view": "manual"}];
  const chatSteps=[{"title": "Ask a question", "text": "Type a question about the app\u2019s sources. Enter sends; Shift+Enter adds a new line.", "target": "#q"}, {"title": "Choose answer depth", "text": "Choose the requested detail level. This does not add evidence when the sources are thin.", "target": "#style"}, {"title": "Inspect the citations", "text": "When an answer arrives, open its numbered citation markers to inspect the sources behind it. Notice missing evidence and source warnings.", "target": "#thread"}, {"title": "Ask a follow-up", "text": "The same conversation keeps the topic. Prior answers are context, not new evidence.", "target": "#q"}, {"title": "Change subjects cleanly", "text": "Use New chat to start a fresh conversation when you move to a different topic.", "target": "#newChat", "alt": "#newTopic"}, {"title": "Bring a document", "text": "Add supported documents or a web link. Review files before uploading. Extraction and source settings affect what the app can use.", "target": "#upload"}, {"title": "Choose source scope", "text": "Choose a collection or document for the next answer. If Source scope is hidden, open the composer ellipsis first.", "target": "#scopeBtn", "alt": "#toolsToggle"}, {"title": "Use a temporary chat", "text": "Temporary conversations are not saved. Saved profiles and uploaded sources stay out. Requests still use the chosen model connection.", "target": "#tempPill"}, {"title": "Find a saved chat", "text": "Search chats to find previous conversations, or start a separate chat.", "target": "#search"}, {"title": "Adjust your reading view", "text": "Reading preferences changes message typography. App-wide design controls live in Configuration.", "target": "#readingBtn"}, {"title": "Export useful work", "text": "Download a conversation as Markdown. Review its contents before sharing.", "target": "#exportChat"}, {"title": "Build or configure an app", "text": "Configuration offers Build with AI and manual settings. Run locally explains how to start on your own machine.", "target": "a[href=\"/settings.html\"]", "alt": "#navToggle"}];
  window.CCTour={chat:(replay=false,onClose)=>show({key:'cc_tour',title:'Quick tour',steps:chatSteps,replay,onClose}),config:(replay=false)=>show({key:'cc_cfg_tour_v1',title:'Configuration guide',steps:configSteps,replay})};
})();
