/* A small everyday surface over the same controls and values. */
(()=>{
 const body=document.body;
 function advanced(){window.CCSettingsSetMode?.('advanced');document.dispatchEvent(new CustomEvent('cc-settings-mode'));}
 function refresh(){
  const simple=body.classList.contains('simple'),state=window.CCSettingsSimple?.state(),baseline=state?.savedAnswer;
  const search=document.querySelector('.settings-search');search?.classList.add('search-open');

  for(const section of document.querySelectorAll('#col>section.tile,#look>section.tile')){
   if(!section.querySelector(':scope>.simple-more')){const b=document.createElement('button');b.type='button';b.className='simple-more mini';b.textContent=section.id==='sec-finish'?'Workspace tools':'More settings';b.onclick=advanced;section.append(b)}
  }
  const model=document.querySelector('#sec-model');if(model){
   if(!model.querySelector('.simple-provider-note')){const note=document.createElement('small');note.className='simple-provider-note h';model.querySelector('#seg').after(note)}
   if(state){const tr=document.querySelector('#testres'),ok=tr?.classList.contains('ok'),assumed=tr?.dataset.assumed==='1';model.querySelector('.simple-provider-note').textContent=state.provider==='mock'?'Demo works offline. No key needed.':(ok&&!assumed?'Connected and ready.':assumed?'Ready. A key is configured on the host.':'Provider selected. Connection not verified.');}


   if(!model.querySelector('.evidence-range')){const ends=document.createElement('small');ends.className='range-endpoints evidence-range';ends.textContent='1 passage · 50 passages';model.querySelector('#topk').closest('label').append(ends)}
   for(const node of model.children){node.classList.toggle('simple-model-hidden',!node.matches('.head,#seg,.simple-provider-note,.two,#apply,.answer-discard,#keybox,#model,.simple-more,label[for=modelPick],.keyrow:has(#modelPick),.testrow,label.check,label:has(#outputLimit)'))}
   const key=model.querySelector('#keybox');if(key&&state)key.classList.toggle('simple-key-needed',state.provider!=='mock'&&state.provider!=='ollama');
   const head=model.querySelector('.head b');if(head)head.textContent=simple?'Answer settings':'Model';
   const temperature=model.querySelector('#temp')?.closest('label');if(temperature&&state){temperature.classList.toggle('simple-temperature-hidden',state.provider==='mock'||(state.provider==='openai'&&/^(gpt-[56]|o[134])/.test((state.model||'').toLowerCase())));if(!temperature.querySelector('.range-endpoints')){const ends=document.createElement('small');ends.className='range-endpoints';ends.textContent='More precise · More creative';temperature.append(ends)}}
   const temp=model.querySelector('.range-setting-label');if(temp){const t=simple?'Answer style':'Temperature';if(temp.firstChild&&temp.firstChild.nodeType===3)temp.firstChild.nodeValue=t;else temp.prepend(t)}
   const label=model.querySelector('#topk')?.closest('label');if(label){const text=label.querySelector('.range-setting-label');if(text){const t=simple?'Evidence passages per answer':'Sources per answer';if(text.firstChild&&text.firstChild.nodeType===3)text.firstChild.nodeValue=t;else text.prepend(t)}}
   const apply=model.querySelector('#apply');if(apply&&apply.dataset.saving!=='true'&&!apply.classList.contains('save-confirmed'))apply.textContent=simple?'Save answer settings':'Apply';
   let scope=model.querySelector('.simple-save-scope');if(!scope){scope=document.createElement('small');scope.className='simple-save-scope h';scope.textContent='For changes to sources or other advanced fields, use Save source and additional fields, then restart the workspace.';scope.style.display='block';apply.after(scope)}
   const scopeIntro=simple?'Save answer settings also saves the provider timeout.':'Apply saves answer settings and the provider timeout.';
   const scopeText=scopeIntro+' For changes to sources or other advanced fields, use Save source and additional fields, then restart the workspace.';
   if(scope.textContent!==scopeText)scope.textContent=scopeText;
   let dirty=model.querySelector('#answerDirty');if(!dirty){dirty=document.createElement('small');dirty.id='answerDirty';dirty.setAttribute('role','status');dirty.className='simple-save-scope h';apply.before(dirty)}const changed=baseline&&state&&(state.provider!==baseline.provider||state.base_url!==(baseline.base_url||'')||Number(model.querySelector('#temp').value)!==baseline.temperature||Number(model.querySelector('#topk').value)!==baseline.top_k||Number(model.querySelector("#outputLimit").value)!==(baseline.max_output_tokens||4096)||state.model!==baseline.model||model.querySelector('#rewrite').checked!==!!baseline.query_rewrite);const saveStatus=apply.dataset.saving==='true'?'Saving answer settings…':changed?'Unsaved answer changes':baseline&&state?.ready&&state.canEdit?'Answer settings are up to date':'';
   if(dirty.textContent!==saveStatus)dirty.textContent=saveStatus;
   dirty.style.visibility=saveStatus?'visible':'hidden';
   dirty.dataset.changed=String(!!changed);body.dataset.answerDirty=changed?'true':'false';
   let discard=model.querySelector('.answer-discard');
   if(!discard){
    discard=document.createElement('button');
    discard.type='button';
    discard.className='go ghost answer-discard';
    discard.textContent='Discard answer edits';
    discard.onclick=()=>{
     if(!window.CCSettingsSimple?.discard())return;
     refresh();
     apply.focus({preventScroll:true});
    };
    apply.after(discard);
   }
   discard.hidden=!changed||!state?.canEdit;
   discard.disabled=apply.dataset.saving==='true';


  }
  const workspace=document.querySelector('#sec-finish');if(workspace&&!workspace.querySelector('.simple-workspace')){const p=document.createElement('p');p.className='simple-workspace';p.textContent='Edit this workspace here. Open the chat to try its current settings.';workspace.prepend(p)}
  if(body.dataset.settingsSection==='presets'){let note=document.querySelector('#sec-presets .simple-appearance-note');if(!note){note=document.createElement('small');note.className='simple-appearance-note h';note.textContent='Appearance changes save automatically after a short pause. Presets change the look only.';document.querySelector('#presets').after(note)}const b=document.querySelector('#sec-presets .head b');if(b)b.textContent='Choose a look'}
 }
 let answerTouched=false;const markAnswerTouched=e=>{if(e.target.closest?.('#sec-model')&&e.target.matches?.('#temp,#topk,#outputLimit,#rewrite,#model,#modelPick,#base,#seg button'))answerTouched=true};document.addEventListener('input',markAnswerTouched);document.addEventListener('change',markAnswerTouched);document.addEventListener('click',markAnswerTouched);document.addEventListener('cc-answer-saved',()=>{answerTouched=false});window.addEventListener('beforeunload',e=>{if(answerTouched&&body.dataset.answerDirty==='true'){e.preventDefault();e.returnValue=''}});document.addEventListener('input',e=>{if(['budgetQuestions','budgetUser','budgetCalls','budgetSpend'].includes(e.target.id)){let s=document.querySelector('#budgetDirty');if(!s){s=document.createElement('p');s.id='budgetDirty';s.setAttribute('role','status');document.querySelector('#saveBudget')?.before(s)}s.textContent='Unsaved budget changes'}});document.addEventListener('cc-budget-saved',e=>{if(!e.detail?.kept)document.querySelector('#budgetDirty')?.remove()});document.addEventListener('cc-settings-nav-ready',refresh);document.addEventListener('cc-settings-boot-ready',refresh);document.addEventListener('cc-answer-ready',refresh);new MutationObserver(refresh).observe(document.querySelector('#apply'),{attributes:true,attributeFilter:['data-saving']});document.addEventListener('cc-settings-mode',refresh);document.addEventListener('cc-answer-saved',e=>{if(e.detail)document.querySelector('#budgetDirty')?.remove();refresh()});document.addEventListener('click',e=>{setTimeout(refresh,0)});document.addEventListener('input',refresh);document.addEventListener('change',refresh);new MutationObserver(()=>refresh()).observe(document.querySelector('#look'),{childList:true});const testBadge=document.querySelector('#testres');if(testBadge)new MutationObserver(()=>refresh()).observe(testBadge,{attributes:true,attributeFilter:['class']});setTimeout(refresh,800);setTimeout(refresh,1600);
})();
