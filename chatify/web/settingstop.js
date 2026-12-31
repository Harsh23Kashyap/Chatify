/* Top-level Configuration view: Build with AI (default) or Manual settings. */
(()=>{
  const KEY='cc_cfg_top_v1';
  const bar=document.createElement('div');bar.className='cfg-path-choice';bar.id='cfgtop';bar.setAttribute('role','navigation');bar.setAttribute('aria-label','Configuration view');
  const mk=(mode,label)=>{const b=document.createElement('button');b.type='button';b.dataset.t=mode;b.innerHTML=label;return b};
  const bBuilder=mk('builder','<span aria-hidden="true">&#10022;</span> Build with AI <small>Describe an app instead</small>');
  const bManual=mk('manual','Manual settings');
  bBuilder.textContent='Build with AI';
  const bGuide=mk('guide','How-to');
  const indicator=document.createElement('i');indicator.className='cfg-route-indicator';indicator.setAttribute('aria-hidden','true');bar.append(indicator,bBuilder,bManual,bGuide);
  function moveIndicator(){const b=bar.querySelector('button.on');if(b){indicator.style.width=b.offsetWidth+'px';indicator.style.height=b.offsetHeight+'px';indicator.style.transform='translate('+b.offsetLeft+'px,'+b.offsetTop+'px)'}}
  new ResizeObserver(moveIndicator).observe(bar);
  const guide=document.createElement('section');guide.id='cfgWalkthrough';guide.className='cfg-walkthrough';guide.hidden=true;guide.setAttribute('aria-label','How-to walkthroughs');
  const guideTitle=document.createElement('h2');guideTitle.textContent='Answer questions from a PDF';
  const guideNote=document.createElement('p');guideNote.textContent='Reconstructed functional walkthrough of a fictional print-support app: upload its handbook PDF, review the prompts, Save, open a separate local workspace, and check real answers against the PDF. Edited recording, not a real-time build or a deployed child service.';
  const guideVideo=document.createElement('video');guideVideo.id='cfgWalkthroughVideo';guideVideo.controls=true;guideVideo.playsInline=true;guideVideo.preload='none';guideVideo.poster=(window.CC_APP_BASE||'')+'/media/paperworks-walkthrough-poster.jpg';guideVideo.src=(window.CC_APP_BASE||'')+'/media/paperworks-walkthrough.mp4';guideVideo.setAttribute('aria-label','Paperworks Help: idea, reviewed AI draft, Save, separate local app and real cited answer');
  const guideChoice=document.createElement('label');guideChoice.className='cfg-walkthrough-choice';guideChoice.textContent='Choose a walkthrough';
  const guideSelect=document.createElement('select');guideSelect.setAttribute('aria-label','Choose a walkthrough');guideSelect.dataset.native='true';
  const walkthroughs=[{id:'paperworks',title:'PDF answers · Paperworks Help',heading:'Answer questions from a PDF',note:guideNote.textContent,video:'paperworks-walkthrough.mp4',poster:'paperworks-walkthrough-poster.jpg',label:guideVideo.getAttribute('aria-label')},{id:'signal-desk',title:'News answers · Signal Desk',heading:'Answer questions from a news API',note:'Reconstructed narrated walkthrough of a reviewed local NewsAPI build: AI suggestions, explicit prompt and source review, Save, a separate workspace, masked private key configuration, manual controls, and a real model answer with its source opened. Developer access is for development/testing, with a 24-hour delay and excerpts rather than full articles. Edited recording; no generated helper execution or public deployment.',video:'signal-desk-walkthrough.mp4',poster:'signal-desk-walkthrough-poster.png',label:'Signal Desk: reviewed AI draft, masked NewsAPI key, manual settings and real cited answer'}];
  // Local media readiness is real browser state, not a simulated progress loop.
  const mediaStatus=document.createElement('p');mediaStatus.id='cfgMediaStatus';mediaStatus.className='cfg-media-status';mediaStatus.setAttribute('role','status');mediaStatus.setAttribute('aria-live','polite');
  const mediaRetry=document.createElement('button');mediaRetry.type='button';mediaRetry.className='go';mediaRetry.textContent='Retry video';mediaRetry.hidden=true;
  const mediaState=(state,text)=>{guideVideo.hidden=state==='error';mediaStatus.dataset.state=state;mediaStatus.textContent=text;mediaRetry.hidden=state!=='error'};
  mediaState('idle','Press Play to load the PDF walkthrough. No video downloads until you choose to play.');
  guideVideo.addEventListener('loadstart',()=>{if(guideVideo.preload==='none'&&guideVideo.paused)return;mediaState('loading','Loading walkthrough...')});
  guideVideo.addEventListener('waiting',()=>mediaState('loading','Loading walkthrough...'));
  guideVideo.addEventListener('playing',()=>mediaState('ready','Walkthrough playing. Use sound and fullscreen controls below.'));
  guideVideo.addEventListener('pause',()=>{if(guideVideo.readyState>=1&&!guideVideo.error)mediaState('ready','Walkthrough paused. Use Play to continue. Use sound and fullscreen controls below.')});
  guideVideo.addEventListener('loadedmetadata',()=>mediaState('ready','Walkthrough ready. Use Play, sound and fullscreen controls below.'));
  guideVideo.addEventListener('error',()=>mediaState('error','This walkthrough could not load. Retry checks the selected file again.'));
  mediaRetry.onclick=()=>{mediaState('loading','Loading walkthrough...');const item=walkthroughs.find(x=>x.id===guideSelect.value);guideVideo.src=(window.CC_APP_BASE||'')+'/media/'+item.video;guideVideo.load()};
  const revealGuideCopy=()=>{if(matchMedia('(prefers-reduced-motion: reduce)').matches||['none','calm'].includes(document.documentElement.dataset.motion))return;for(const n of[guideTitle,guideNote]){n.getAnimations().forEach(a=>a.cancel());n.animate([{opacity:.4,transform:'translateY(6px)'},{opacity:1,transform:'translateY(0)'}],{duration:220,easing:'cubic-bezier(.22,1,.36,1)'})}};
  for(const item of walkthroughs){const option=document.createElement('option');option.value=item.id;option.textContent=item.title;guideSelect.append(option)}
  guideSelect.onchange=()=>{const item=walkthroughs.find(x=>x.id===guideSelect.value);guideVideo.pause();mediaState('idle',item.id==='paperworks'?'Press Play to load the PDF walkthrough.':'Press Play to load the news API walkthrough.');revealGuideCopy();guideTitle.textContent=item.heading;guideNote.textContent=item.note;guideVideo.src=(window.CC_APP_BASE||'')+'/media/'+item.video;guideVideo.poster=(window.CC_APP_BASE||'')+'/media/'+item.poster;guideVideo.setAttribute('aria-label',item.label);guideVideo.load()};guideChoice.append(guideSelect);
  document.addEventListener('visibilitychange',()=>{if(document.hidden)guideVideo.pause()});
  const guideBack=document.createElement('button');guideBack.type='button';guideBack.className='go';guideBack.textContent='Start building';guideBack.onclick=()=>set('builder');guide.append(guideChoice,guideTitle,guideNote,mediaStatus,mediaRetry,guideVideo,guideBack);
  if(new URLSearchParams(location.search).get('setup')==='1'){const setupGuide=document.createElement('section');setupGuide.className='workspace-first-setup';setupGuide.setAttribute('aria-label','Finish setting up this app');const title=document.createElement('h2');title.textContent='Your workspace is open. Finish setup first.';const steps=document.createElement('ol');for(const text of ['Check your model connection below. A local workspace can reuse your configured model key. A hosted demo workspace does not receive the host key: add your own key there.','Check your sources: add required service access and run a source test. A title or API recommendation is not a connected source.','Open Chat when you are ready. A successful source test checks that request only; it does not guarantee later answers.']){const li=document.createElement('li');li.textContent=text;steps.append(li)}const links=document.createElement('div');for(const [label,hash] of [['Model and key','#sec-model'],['Sources and tests','#sec-search']]){const a=document.createElement('a');a.href=hash;a.textContent=label;a.onclick=()=>set('manual');links.append(a)}setupGuide.append(title,steps,links);document.getElementById('lead')?.after(setupGuide)}
  const lead=document.getElementById('lead');(lead||document.querySelector('main.card')).after(bar);bar.after(guide);
  function set(mode,persist){
    const m=['manual','guide'].includes(mode)?mode:'builder';
    document.body.classList.toggle('cfgtop-guide',m==='guide');guide.hidden=m!=='guide';if(m!=='guide')guideVideo.pause();
    document.body.classList.toggle('cfgtop-builder',m==='builder');
    document.body.classList.toggle('cfgtop-manual',m==='manual');
    for(const b of [bBuilder,bManual,bGuide]){const on=b.dataset.t===m;b.setAttribute('aria-current',on?'page':'false');b.classList.toggle('on',on);b.hidden=false}
    if(persist!==false){try{localStorage.setItem(KEY,m)}catch(e){} if(m!=='manual'&&location.hash.startsWith('#sec-'))history.replaceState(null,'',location.pathname+location.search)}
    requestAnimationFrame(moveIndicator);document.dispatchEvent(new CustomEvent('cc-settings-topmode',{detail:m}));
  }
  bar.addEventListener('click',e=>{const b=e.target.closest('button[data-t]');if(b)set(b.dataset.t)});
  /* Any navigation into a manual section (search results, guide, deep links, todo shortcuts) opens the Manual view. */
  document.addEventListener('click',e=>{const t=e.target;if(t.closest&&t.closest('#menu a,.category-tabs button'))set('manual')},true);
  const setText=(sel,text)=>{const n=hero&&hero.querySelector(sel);if(n)n.textContent=text};
  const hero=document.querySelector('.builder-hero');
  if(hero){
    const studio=document.createElement('section');studio.className='cfg-studio';studio.setAttribute('aria-label','Build your app');hero.before(studio);studio.append(hero);
    setText('.builder-hero-title','What would you like to build?');
    setText('.builder-hero-sub','Start with an idea, then review the draft and try it in a separate workspace.');
    setText('.builder-hero-sub-m','Start with an idea, then review the draft and try it in a separate workspace.');
    const composer=document.createElement('div');composer.className='cfg-composer';
    const label=document.createElement('label');label.htmlFor='cfgIdea';label.textContent='What should your app help people do?';
    const idea=document.createElement('textarea');idea.id='cfgIdea';idea.rows=4;idea.maxLength=4000;idea.placeholder='A diet assistant that answers from my nutrition guidelines, explains its sources, and helps me plan meals...';
    composer.append(label,idea);
    const starterLink=document.createElement('a');
    starterLink.className='cfg-starter-link';
    starterLink.href=(window.CC_APP_BASE||'')+'/build.html';
    starterLink.textContent='Open guided setup';
    starterLink.addEventListener('click',()=>{
      if(!idea.value.trim())return;
      const sources=[...composer.querySelectorAll('input[data-source-plan]:checked')].map(input=>input.dataset.sourcePlan);
      const text=idea.value.trim();
      try{
        sessionStorage.setItem('cc_build_setup_v2:'+(window.CC_APP_BASE||''),JSON.stringify({brief:text,matchedBrief:sources.length?text:'',sources}));
      }catch(_){}
    });
    const modelState=document.createElement('p');
    modelState.className='cfg-model-readiness';
    modelState.setAttribute('role','status');
    const updateModelState=()=>{
      const selected=window.CCSettingsSimple?.state();
      if(!selected?.ready)return;
      const saved=selected.savedModel;
      const model=saved?.model;
      const provider=saved?.provider;
      const available=model&&provider!=='mock'&&(['ollama','openai_compatible'].includes(provider)||saved.key?.has||saved.key?.needed===false);
      const message=available?'Setup model selected · '+model:provider==='mock'?'Offline Demo · a starter works without AI':'Choose a model in the builder to draft with AI';
      if(modelState.textContent!==message)modelState.textContent=message;
      starterLink.textContent=provider==='mock'?'Create a starter without AI':'Open guided setup';
    };
    const identity=document.createElement('div');
    identity.className='cfg-build-entry';
    identity.append(modelState,starterLink);
    composer.before(identity);
    for(const event of ['cc-settings-nav-ready','cc-answer-saved','cc-settings-topmode'])document.addEventListener(event,updateModelState);
    updateModelState();
    // Character-count component adapted from the supplied textarea pattern.
    // Keep the existing 4000-character contract and never send on typing.
    const ideaCount=document.createElement('small');ideaCount.className='cfg-idea-count';ideaCount.id='cfgIdeaCount';idea.setAttribute('aria-describedby',ideaCount.id);
    // Adapt the supplied autosize/threshold pattern without changing maxlength semantics.
    const ideaLimit=document.createElement('span');ideaLimit.className='cfg-idea-limit';ideaLimit.setAttribute('role','status');ideaLimit.setAttribute('aria-live','polite');
    let ideaBand='ok',ideaSpeakTimer;
    const fitIdea=()=>{if(!idea.getClientRects().length)return;idea.style.height='auto';idea.style.height=Math.min(320,Math.max(136,idea.scrollHeight+2))+'px'};
    const updateIdeaCount=()=>{const used=idea.value.length,left=idea.maxLength-used;ideaCount.textContent=used.toLocaleString()+' / '+idea.maxLength.toLocaleString()+' characters';ideaCount.dataset.near=String(left<=200);const band=left<=0?'limit':left<=200?'near':'ok';if(band!==ideaBand){ideaBand=band;clearTimeout(ideaSpeakTimer);ideaSpeakTimer=setTimeout(()=>{const remaining=idea.maxLength-idea.value.length;ideaLimit.textContent=remaining<=0?'Character limit reached. Shorten the idea to add more.':remaining<=200?remaining+' characters left.':''},700)}fitIdea()};
    window.addEventListener('resize',fitIdea);document.addEventListener('cc-settings-topmode',()=>requestAnimationFrame(fitIdea));
    idea.after(ideaCount,ideaLimit);idea.addEventListener('input',updateIdeaCount);updateIdeaCount();const heroCopy=hero.querySelector('.builder-hero-copy');(heroCopy||hero).after(composer);
    const entry=hero.querySelector('.app-builder-open');if(entry){const entryLabel=entry.querySelector('span');if(entryLabel)entryLabel.textContent='Build with AI';
    entry.addEventListener('click',()=>{if(idea.value.trim())queueMicrotask(()=>{const brief=document.getElementById('builderBrief');if(brief&&!brief.value.trim()){brief.value=idea.value.trim();brief.dispatchEvent(new Event('input',{bubbles:true}))}})})}
    const costNote=document.createElement('p');costNote.className='builder-hero-cost h';costNote.textContent='AI drafts the app for you to review. A build may send several requests to your selected model and incur charges.';composer.append(costNote);
    const ideaTools=document.createElement('div');ideaTools.className='cfg-idea-tools';const improve=document.createElement('button');improve.type='button';improve.id='cfgImproveIdea';improve.className='cfg-improve-idea';improve.innerHTML='<svg viewBox="0 0 20 20" fill="none" aria-hidden="true"><path d="m4 16 9-9 3 3-9 9M12 3v3M17 4l-2 2M17 8h3" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/></svg> Refine description with AI';const undoIdea=document.createElement('button');undoIdea.type='button';undoIdea.className='cfg-idea-undo';undoIdea.textContent='Restore original';undoIdea.hidden=true;const refineConsent=document.createElement('p');refineConsent.className='cfg-refine-note h';refineConsent.id='cfgImproveCost';refineConsent.textContent='Refining sends this idea to your selected model. One request may cost money. It does not build or apply your app.';improve.setAttribute('aria-describedby',refineConsent.id);const refineStatus=document.createElement('p');refineStatus.id='cfgImproveStatus';refineStatus.setAttribute('role','status');refineStatus.setAttribute('aria-live','polite');const proposal=document.createElement('section');proposal.className='cfg-idea-proposal';proposal.hidden=true;const proposalText=document.createElement('textarea');proposalText.setAttribute('aria-label','Suggested improved idea');proposalText.rows=6;const useProposal=document.createElement('button');useProposal.type='button';useProposal.textContent='Use suggested idea';proposal.append(proposalText,useProposal);let refining=false,originalIdea='',appliedIdea='',proposedIdea='';const improveReady=()=>{improve.disabled=refining||!idea.value.trim();improve.setAttribute('aria-busy',String(refining))};idea.addEventListener('input',()=>{improveReady();if(!refining&&!idea.value.trim()){refineStatus.textContent='';proposal.hidden=true;undoIdea.hidden=true}});undoIdea.onclick=()=>{if(idea.value!==appliedIdea){refineStatus.textContent='Your text changed after the suggestion. Restore was not applied.';return}idea.value=originalIdea;idea.dispatchEvent(new Event('input',{bubbles:true}));undoIdea.hidden=true;refineStatus.textContent='Original idea restored.'};useProposal.onclick=()=>{originalIdea=idea.value;appliedIdea=proposalText.value;idea.value=appliedIdea;idea.dispatchEvent(new Event('input',{bubbles:true}));proposal.hidden=true;undoIdea.hidden=false;refineStatus.textContent='Suggested idea added. Review and edit before building.'};improve.onclick=async()=>{if(improve.disabled)return;const snapshot=idea.value;const state=window.CCSettingsSimple?.state();if(!state?.canEdit||!state.model||state.provider==='mock'){refineStatus.textContent='Choose a real model and save its key in Manual settings first. Your idea is unchanged.';return}refining=true;improve.textContent='Improving idea...';refineStatus.textContent='Expanding your idea. This does not start a build.';improveReady();try{const headers={'Content-Type':'application/json'},token=localStorage.getItem('cc_token');if(token)headers.Authorization='Bearer '+token;const r=await fetch('/api/settings/build/refine',{method:'POST',headers,body:JSON.stringify({brief:snapshot,consent:true,explicit_selection:true,selection:{provider:state.provider,model:state.model,base_url:state.base_url||''}}),signal:AbortSignal.timeout(90000)});const result=await r.json();if(!r.ok)throw Error(result.error||'Could not improve the idea');if(typeof result.brief!=='string'||!result.brief.trim()||result.brief.length>4000)throw Error('The model returned an unusable suggestion');if(idea.value!==snapshot){proposedIdea=result.brief;proposalText.value=proposedIdea;proposal.hidden=false;refineStatus.textContent='You edited the idea while waiting. Your text is kept; review the separate suggestion below.'}else{originalIdea=snapshot;appliedIdea=result.brief;idea.value=appliedIdea;idea.dispatchEvent(new Event('input',{bubbles:true}));undoIdea.hidden=false;refineStatus.textContent='Idea expanded. Review and edit it, then choose Build with AI to create a setup draft.'}}catch(error){refineStatus.textContent=(error.name==='TimeoutError'?'The request timed out and may have reached the model. No automatic retry.':error.message)+ ' Your current text is unchanged.'}finally{refining=false;improve.textContent='Refine description with AI';improveReady()}};const ideaGuide=document.createElement('p');ideaGuide.className='cfg-idea-guide';ideaGuide.textContent='Describe the job, your sources, and who will use this app.';composer.prepend(ideaGuide);ideaTools.append(improve,undoIdea);idea.after(refineConsent,ideaTools,refineStatus,proposal);improveReady();
    const heroExamples=[idea.placeholder,'A study buddy that quizzes me on my own lecture notes and cites the page it used...','A support assistant that answers customer questions from our help center articles...','A research aide that reads papers I upload and answers with citations...'];let hx=0,heroTimer=null;const heroCalm=matchMedia('(prefers-reduced-motion: reduce)');const heroMotionAllowed=()=>!heroCalm.matches&&!['none','calm'].includes(document.documentElement.dataset.motion);const rotateHero=()=>{if(!heroMotionAllowed()||!document.body.classList.contains('cfgtop-builder')||idea.value||document.activeElement===idea||document.hidden)return;hx=(hx+1)%heroExamples.length;idea.placeholder=heroExamples[hx]};const startHero=()=>{clearInterval(heroTimer);heroTimer=null;if(document.documentElement.hasAttribute('data-motion')&&heroMotionAllowed())heroTimer=setInterval(rotateHero,4500)};heroCalm.addEventListener('change',startHero);new MutationObserver(startHero).observe(document.documentElement,{attributes:true,attributeFilter:['data-motion']});startHero();
    hero.querySelector('.builder-hero-note')?.remove();
    const preview=document.createElement('aside');preview.className='cfg-chat-preview cfg-video-break';preview.setAttribute('aria-label','Optional video break');
    const unavailable=document.createElement('p');unavailable.className='cfg-video-copy';unavailable.textContent='Feature stories are being rebuilt and reviewed. No video is available here yet; your build is unaffected.';preview.append(unavailable);studio.append(preview);window.CCVideoBreak?.mount(preview);

  }
  window.CCSettingsTop={set:set};
  let initial='builder';try{initial=localStorage.getItem(KEY)||'builder'}catch(e){}
  if(location.hash.startsWith('#sec-')||new URLSearchParams(location.search).get('setup')==='1')initial='manual';
  set(initial,new URLSearchParams(location.search).get('setup')==='1');
  window.addEventListener('popstate',()=>{if(location.hash.startsWith('#sec-'))set('manual',false)});
})();
