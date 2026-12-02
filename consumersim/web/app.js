/* ConsumerSim: explicit inputs, inspectable AI hypotheses, separate human validation. */
(() => {
  'use strict';
  const $ = id => document.getElementById(id);
  const all = selector => [...document.querySelectorAll(selector)];
  const esc = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  let study = null, currentStep = 'brief', busy = false, panelRequest = 0;
  let hostedDemo = false;
  let aiConfigured = false;
  const browserStore = window.ConsumerSimStorage;
  const examples = {
    drink: {idea:'A $2.49 zero-sugar electrolyte drink sold at campus convenience stores. It offers hydration without the high caffeine of an energy drink.', audience:'College students who work out and buy drinks on campus', current_solution:'Water, sports drinks, and energy drinks', alternative:'The same zero-sugar electrolyte drink in a $7.99 four-pack at campus stores instead of a $2.49 single can.'},
    app: {idea:'A $14.99/month fitness app combining personalized workout plans and AI meal suggestions in one subscription, replacing a $9.99 workout-only plan.', audience:'Existing fitness-app subscribers who plan their own meals', current_solution:'A $9.99 workout app plus free meal-planning resources', alternative:'Keep the $9.99/month workout plan and offer optional AI meal suggestions as a $3/month add-on.'},
    bundle: {idea:'A $25 weekly campus pickup bundle with ingredients and simple recipes for five vegetarian dinners, designed to reduce grocery planning.', audience:'Students who cook vegetarian food in a shared kitchen', current_solution:'Grocery shopping, dining halls, or takeout', alternative:'A $6 single vegetarian meal kit picked up on campus with no weekly commitment.'}
  };
  async function api(path, body) {
    let response;
    try { response = await fetch(path, body === undefined ? {} : {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(body)}); }
    catch { throw new Error('Cannot reach ConsumerSim. Start the local server and try again.'); }
    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
      const detail = Array.isArray(data.detail) ? data.detail.map(x => x.msg).join(' ') : data.detail;
      throw new Error(detail || 'This request could not be completed. Please try again.');
    }
    return data;
  }
  function notify(message, error = false) { $('toast').textContent = message; $('toast').classList.toggle('error',error); $('toast').hidden = false; $('toast').scrollIntoView({block:'nearest',behavior:'smooth'}); }
  function showView(name) {
    if (busy) return;
    ['studio','history','guide'].forEach(x => $('view-'+x).hidden = name !== x);
    all('[data-view]').forEach(x => x.classList.toggle('active', x.dataset.view === name));
    $('pageLabel').textContent = {studio:'Concept studio',history:'Saved studies',guide:'How to use this'}[name];
    $('toast').hidden = true;
    if (name === 'history') loadHistory();
  }
  function showStep(name) {
    if (busy) return;
    currentStep = name;
    $('view-studio').classList.toggle('study-in-progress', name !== 'brief');
    ['brief','audience','results'].forEach((x,i) => {
      $('step-'+x).hidden = x !== name;
      const button = document.querySelector(`[data-step="${x}"]`);
      button.classList.toggle('active', x === name);
      button.classList.toggle('done', i < ['brief','audience','results'].indexOf(name));
      if (x === name) button.setAttribute('aria-current','step'); else button.removeAttribute('aria-current');
    });
    $('toast').hidden = true;
    window.scrollTo({top:0,behavior:'smooth'});
  }
  function payload() {
    return {idea:$('idea').value.trim(), audience:$('audience').value.trim(), alternative:$('compareToggle').checked ? $('alternative').value.trim() : '', current_solution:$('currentSolution').value.trim(), question:$('question').value, source:document.querySelector('[name="source"]:checked').value, version_id:$('versionSelect').value, consent:$('consent').checked, use_ai:!$('planOnly').checked};
  }
  function validateBrief() {
    $('alternative').setCustomValidity('');
    if (!$('briefForm').reportValidity()) return false;
    if ($('compareToggle').checked && $('alternative').value.trim().length < 12) { $('alternative').setCustomValidity('Describe a different second offer in at least 12 characters.'); $('alternative').reportValidity(); return false; }
    if ($('compareToggle').checked && $('alternative').value.trim().toLowerCase() === $('idea').value.trim().toLowerCase()) { $('alternative').setCustomValidity('Options A and B are identical. Change the price, format, benefit, or commitment.'); $('alternative').reportValidity(); return false; }
    return true;
  }
  function fillBrief(brief) {
    $('idea').value = brief.idea || ''; $('audience').value = brief.audience || ''; $('currentSolution').value = brief.current_solution || '';
    if ([...$('question').options].some(o => o.value === brief.question)) $('question').value = brief.question;
    $('compareToggle').checked = !!brief.alternative; $('alternativeField').hidden = !brief.alternative; $('alternative').value = brief.alternative || ''; $('alternative').setCustomValidity('');
    const source = brief.source || 'example';
    all('[name="source"]').forEach(input => input.checked = input.value === source);
    all('.source-card').forEach(c => c.classList.toggle('selected', c.querySelector('input').checked));
    $('uploadCard').hidden = source !== 'company_data';
    if (brief.version_id) $('versionSelect').value = brief.version_id;
    $('consent').checked = false;
    $('planOnly').checked = !aiConfigured || brief.use_ai === false;
    $('runStudy').innerHTML = $('planOnly').checked ? 'Create interview plan <span>→</span>' : 'Explore this idea <span>↗</span>';
    all('.example-button').forEach(b => b.classList.remove('selected'));
    persistDraft();
  }
  all('[data-view]').forEach(b => b.addEventListener('click', () => showView(b.dataset.view)));
  $('guideButton').addEventListener('click', () => showView('guide'));
  all('[data-back]').forEach(b => b.addEventListener('click', () => showStep(b.dataset.back)));
  all('[data-step]').forEach(b => b.addEventListener('click', async () => {
    if (b.dataset.step === 'audience') { showStep('brief'); if (!validateBrief()) return; showStep('audience'); await loadPanel(); }
    else showStep(b.dataset.step);
  }));
  all('.example-button').forEach(b => b.addEventListener('click', () => {
    fillBrief(examples[b.dataset.example]); b.classList.add('selected');
    $('compareToggle').checked = true; $('alternativeField').hidden = false;
  }));
  $('alternative').addEventListener('input', () => $('alternative').setCustomValidity(''));
  $('compareToggle').addEventListener('change', () => { $('alternativeField').hidden = !$('compareToggle').checked; $('alternative').setCustomValidity(''); });
  // Preserve a draft on this device; imported customer data and API keys are never stored in the browser.
  try { const draft = JSON.parse(localStorage.getItem('consumersim-draft') || 'null'); if(draft) fillBrief(draft); } catch {}
  function persistDraft() { try { const p = payload(); localStorage.setItem('consumersim-draft',JSON.stringify({idea:p.idea,audience:p.audience,current_solution:p.current_solution,alternative:p.alternative,question:p.question})); } catch {} }
  $('briefForm').addEventListener('input', persistDraft);
  $('briefForm').addEventListener('submit', async e => { e.preventDefault(); if (!validateBrief()) return; showStep('audience'); await loadPanel(); });
  all('[name="source"]').forEach(input => input.addEventListener('change', async () => { all('.source-card').forEach(c => c.classList.toggle('selected',c.querySelector('input').checked)); $('uploadCard').hidden = payload().source !== 'company_data'; await loadPanel(); }));
  $('versionSelect').addEventListener('change', loadPanel);
  async function loadPanel() {
    const request = ++panelRequest;
    $('panelGrid').innerHTML = ''; $('panelMeta').textContent = 'Loading the perspectives for this study…';
    $('runStudy').disabled = true;
    if (payload().source === 'company_data' && !payload().version_id) { $('panelMeta').textContent = 'Select a saved survey or import data to preview the profiles.'; return; }
    try {
      const p = await api('/api/studies/panel', payload());
      if (request !== panelRequest) return;
      $('panelMeta').textContent = `${p.panel.length} perspectives · ${p.metadata.independent_respondents} independent source respondents · ${p.metadata.note}`;
      $('panelGrid').innerHTML = p.panel.map((x,i) => `<article class="persona-card"><span class="avatar">${String(i+1).padStart(2,'0')}</span><h3>${esc(x.name)}</h3><p>${esc(typeof x.context === 'string' ? x.context : Object.entries(x.context).filter(([,v]) => v !== null && v !== '').map(([k,v]) => `${k.replaceAll('_',' ')}: ${Array.isArray(v)?v.join(', '):v}`).join(' · '))}</p><small>${esc(x.focus)}</small></article>`).join('');
      $('runStudy').disabled = false;
    } catch(e) { if (request === panelRequest) { $('panelMeta').textContent = e.message; notify(e.message,true); } }
  }
  async function loadVersions(selected = '') {
    const r = await api('/api/versions');
    $('versionSelect').innerHTML = '<option value="">Choose a saved dataset</option>' + r.versions.map(v => `<option value="${esc(v.version_id)}">${esc(v.original_filename)} · ${v.response_count} records${v.synthetic?' · synthetic':''}</option>`).join('');
    if (selected) $('versionSelect').value = selected;
  }
  $('datasetFile').addEventListener('change', async e => {
    const file = e.target.files[0]; if (!file) return;
    if (file.size > 20*1024*1024) { notify('Choose a file smaller than 20 MB.',true); return; }
    $('runStudy').disabled = true; $('panelMeta').textContent = 'Importing and checking the survey…';
    try {
      const form = new FormData(); form.append('file',file);
      const response = await fetch('/api/versions',{method:'POST',body:form}); const result = await response.json();
      if (!response.ok) throw new Error(result.detail || 'Could not import this file.');
      await loadVersions(result.version_id); await loadPanel();
    } catch(e) { notify(e.message,true); $('panelMeta').textContent = 'Import failed. Select a saved dataset or try a supported file.'; }
    finally { e.target.value = ''; }
  });
  $('planOnly').addEventListener('change', () => { $('runStudy').innerHTML = $('planOnly').checked ? 'Create interview plan <span>→</span>' : 'Explore this idea <span>↗</span>'; });
  $('runStudy').addEventListener('click', async () => {
    if (busy) return;
    const p = payload();
    if (p.source === 'company_data' && p.use_ai && !p.consent) { notify('Confirm permission to share selected profile fields, or choose interview plan only.',true); $('consent').focus(); return; }
    if (p.source === 'company_data' && !p.version_id) { notify('Select customer data first.',true); return; }
    busy = true; $('runStudy').disabled = true; $('step-audience').hidden = true; $('busyState').hidden = false; $('toast').hidden = true;
    all('.workflow-step,.nav-item').forEach(b => b.disabled = true);
    let completed = false, failure = '';
    try { const next = await api('/api/studies',p); renderStudy(next); study = next; completed = true; if(hostedDemo) { try { browserStore.saveStudy(next); } catch(e) { failure = e.message; } } }
    catch(e) { failure = e.message; }
    finally { busy = false; $('busyState').hidden = true; $('runStudy').disabled = false; all('.workflow-step,.nav-item').forEach(b => b.disabled = false); showStep(completed ? 'results' : 'audience'); if(failure) notify(failure,true); loadHistoryCount(); }
  });
  function selectTab(name) {
    ['insights','interviews','evidence','method'].forEach(x => { $('tab-'+x).hidden = x !== name; document.querySelector(`[data-tab="${x}"]`).setAttribute('aria-selected',String(x === name)); });
  }
  all('[data-tab]').forEach(b => b.addEventListener('click', () => selectTab(b.dataset.tab)));
  all('[data-tab]').forEach((b,i) => {
    const name=b.dataset.tab;b.id='result-tab-'+name;b.setAttribute('aria-controls','tab-'+name);$('tab-'+name).setAttribute('aria-labelledby',b.id);
    b.addEventListener('keydown',e=>{const tabs=all('[data-tab]');let next=i;if(e.key==='ArrowRight')next=(i+1)%tabs.length;else if(e.key==='ArrowLeft')next=(i+tabs.length-1)%tabs.length;else if(e.key==='Home')next=0;else if(e.key==='End')next=tabs.length-1;else return;e.preventDefault();selectTab(tabs[next].dataset.tab);tabs[next].focus();});
  });
  $('openInterviews').addEventListener('click', () => { selectTab('interviews'); $('tab-interviews').scrollIntoView({behavior:'smooth',block:'start'}); });
  const stanceLabels = {interested:'Possible appeal',uncertain:'Needs clarification',unconvinced:'Potential resistance'};
  function renderStudy(r) {
    $('resultsEmpty').hidden = true; $('studyResults').hidden = false;
    const isAI = r.engine === 'gemini', options = r.brief.alternative ? ['A','B'] : ['A'];
    $('resultSummary').innerHTML = `<div class="result-hero"><span class="method-pill ${isAI?'':'offline'}">${isAI?'AI HYPOTHESES · NOT CUSTOMER FEEDBACK':'INTERVIEW PLAN · NO SIMULATED REACTIONS'}</span><h3>${esc(r.takeaway)}</h3><p>${esc(r.tradeoff)}</p></div><div class="offer-grid ${options.length===1?'single':''}"><div class="offer-card"><strong>OPTION A</strong><p>${esc(r.brief.idea)}</p></div>${r.brief.alternative?`<div class="offer-card"><strong>OPTION B</strong><p>${esc(r.brief.alternative)}</p></div>`:''}</div><div class="result-meta"><span>Audience: ${esc(r.brief.audience)}</span><span>${isAI?r.panel.length:0} perspectives analyzed</span><span>0 real customer responses collected in this study</span></div>`;
    $('tab-insights').innerHTML = isAI ? `<p class="insight-caption">Each card is a conditional AI analysis, not a quote from a customer. Compare A and B within the same perspective.</p><div class="reaction-grid">${r.panel.map((p,i) => `<article class="reaction-card"><div class="reaction-head"><span class="avatar">${String(i+1).padStart(2,'0')}</span><div><h3>${esc(p.name)}</h3><small>${esc(p.focus)}</small></div></div>${options.map(option => { const x = r.reactions.find(x => x.persona_id === p.persona_id && x.option === option); if (!x) return ''; return `<div class="reaction-option"><span class="stance ${esc(x.stance)}">${options.length===2?'OPTION '+option+' · ':''}${esc(stanceLabels[x.stance] || x.stance)}</span><p><b>What could appeal:</b> ${esc(x.appeal)}</p><p><b>What could stop them:</b> ${esc(x.concern)}</p><p class="question"><b>Ask a real customer:</b> ${esc(x.question)}</p></div>`; }).join('')}</article>`).join('')}</div>` : `<div class="empty-state"><span>◎</span><h2>No AI reactions were generated.</h2><p>${esc(r.ai_status)}</p><button class="button secondary" id="offlinePlan">Use the customer interview plan →</button></div>`;
    $('offlinePlan')?.addEventListener('click', () => selectTab('interviews'));
    $('tab-interviews').innerHTML = `<p class="insight-caption">Recruit five people who match “${esc(r.brief.audience)}”. Explain the study and ask permission to take notes. These are proposed steps, not completed user tests.</p>${r.interview_plan.map((x,i) => `<article class="interview-step"><span class="interview-index">0${i+1}</span><div><h3>${esc(x.title)}</h3><p>${esc(x.question)}</p><small>Record: ${esc(x.measure)}</small></div></article>`).join('')}${r.experiments.length?`<div class="card"><span class="tiny-label">ADDITIONAL AI-SUGGESTED EXPERIMENTS</span><ul class="experiment-list">${r.experiments.map(x => `<li>${esc(x)}</li>`).join('')}</ul></div>`:''}<div class="card" style="margin-top:16px"><h3>What to record for your project</h3><p class="insight-caption">Participant ID (no names needed) · audience fit · actual current behavior · choice and reason · requested change · trial or follow-up commitment.</p><button class="button secondary" id="downloadNotes">Download interview notes template ↓</button></div>`;
    $('downloadNotes').addEventListener('click', () => download('ConsumerSim_Interview_Notes.csv','Participant ID,Date,Audience fit,Current behavior,Choice (A/B/current/neither),Reason,Requested change,Follow-up commitment,Observed or self-reported\n','text/csv'));
    $('tab-method').innerHTML = `<article class="card method-card"><span class="tiny-label">THE AUDIT TRAIL</span><h3>What was actually analyzed?</h3><ul><li>Source: ${esc(r.panel_meta.source)}. ${esc(r.panel_meta.note)}</li><li>${r.panel_meta.records} available profiles or lenses; ${r.panel.length} selected; ${isAI?r.reactions.length:0} generated offer-level reactions.</li><li>${r.panel_meta.independent_respondents} independent source respondents. This count is source provenance, not people interviewed about this offer.</li><li>Method: ${isAI?'Google Gemini · '+esc(r.model):'Structured interview planning; no AI results'}.</li><li>Focus: ${esc(r.brief.question)}</li><li>Study saved ${esc(new Date(r.created_at).toLocaleString())}. ID: ${esc(r.study_id)}</li></ul><h3>How to interpret this</h3><p>${esc(r.methodology)}</p><p>“Possible appeal”, “needs clarification”, and “potential resistance” describe generated viewpoints. They are not purchase probabilities. We show no adoption percentage or statistical confidence interval.</p><h3>What went to the provider?</h3><p>${isAI?'Your offer, alternative, audience, research question, and the profile fields shown in the perspectives step.':'No completed AI analysis is available for this study. If AI was requested, a provider call may have been attempted.'} Customer profile inputs use a restricted field list. API keys and held-out labels are excluded from saved studies.</p></article>`;
    const evidenceCount = document.createElement('span'); evidenceCount.id = 'humanEvidenceCount';
    $('resultSummary').querySelector('.result-meta').lastElementChild.replaceWith(evidenceCount);
    window.ConsumerSimEvidence.render(r);
    selectTab(isAI?'insights':'interviews');
  }
  $('editStudy').addEventListener('click', () => { if(study) fillBrief(study.brief); showStep('brief'); });
  function download(filename, text, type='text/markdown;charset=utf-8') {
    const url = URL.createObjectURL(new Blob([text],{type})); const a = document.createElement('a'); a.href=url; a.download=filename; a.click(); setTimeout(() => URL.revokeObjectURL(url),1000);
  }
  $('exportStudy').addEventListener('click', () => {
    if (!study) return; const r=study;
    const lines = ['# ConsumerSim — Decision Brief', '', `Study: ${r.study_id}`, `Date: ${r.created_at}`, '', '## The decision', `Audience: ${r.brief.audience}`, `Question: ${r.brief.question}`, `Current solution: ${r.brief.current_solution || 'Not specified'}`, `Option A: ${r.brief.idea}`, ...(r.brief.alternative?[`Option B: ${r.brief.alternative}`]:[]), '', '## Takeaway (hypothesis)', r.takeaway, r.tradeoff, '', '## Source and method', `Source: ${r.panel_meta.source}`, r.panel_meta.note, `Selected perspectives: ${r.panel.length}; generated reactions: ${r.reactions.length}`, `Independent source respondents: ${r.panel_meta.independent_respondents}; actual interviews about this offer recorded here: 0`, `Engine: ${r.engine}; model: ${r.model || 'None'}`, r.ai_status, '', '## Generated perspectives — not customer feedback', ...r.reactions.flatMap(x=>[`### ${r.panel.find(p=>p.persona_id===x.persona_id)?.name || x.persona_id} · Option ${x.option}`,`What could appeal: ${x.appeal}`,`What could stop them: ${x.concern}`,`Ask a real customer: ${x.question}`, '']), '## Customer interview plan', ...r.interview_plan.flatMap((x,i)=>[`${i+1}. ${x.title}`,x.question,`Record: ${x.measure}`, '']), '## Proposed experiments', ...r.experiments.map(x=>'- '+x), '', '## Limitations', r.methodology];
    const counts = window.ConsumerSimEvidence.count(r.study_id);
    const evidence = window.ConsumerSimEvidence.markdown(r.study_id);
    const corrected = lines.map(line => typeof line === 'string' ? line.replace('actual interviews about this offer recorded here: 0', `user-entered interview notes: ${counts.notes} (${counts.participants} participant labels, unverified)`) : line);
    download(`ConsumerSim_${r.study_id}.md`,[...corrected, ...evidence].join('\n\n'));
  });
  async function historyItems() { return hostedDemo ? {studies:browserStore.studies().map(s=>({study_id:s.study_id,idea:s.brief.idea,created_at:s.created_at,engine:s.engine}))} : api('/api/studies'); }
  async function loadHistoryCount() { try { const r = await historyItems(); $('historyCount').textContent = r.studies.length; } catch {} }
  async function loadHistory() {
    $('historyList').innerHTML = '<p class="insight-caption">Loading saved studies…</p>';
    try {
      const r = await historyItems(); $('historyCount').textContent = r.studies.length;
      $('historyList').innerHTML = r.studies.length ? r.studies.map(s => `<button class="history-card" data-study="${esc(s.study_id)}"><div><h3>${esc(s.idea)}</h3><small>${esc(new Date(s.created_at).toLocaleString())} · ${s.engine==='gemini'?'AI hypotheses':'Interview plan'}</small></div><span>↗</span></button>`).join('') : '<div class="empty-state"><span>▤</span><h2>Your first study starts in the concept studio.</h2><p>Saved studies will appear here after you explore an idea.</p><button class="button primary" id="firstStudy">Start a study →</button></div>';
      $('firstStudy')?.addEventListener('click', () => { showView('studio'); showStep('brief'); });
      all('[data-study]').forEach(b => b.addEventListener('click',async () => { try { study = hostedDemo ? browserStore.study(b.dataset.study) : await api('/api/studies/'+encodeURIComponent(b.dataset.study)); if(!study) throw new Error('This study is no longer available in this browser.'); renderStudy(study); showView('studio'); showStep('results'); } catch(e) { notify(e.message,true); } }));
    } catch(e) { $('historyList').textContent=e.message; }
  }
  $('feedbackForm').addEventListener('submit',async e => {
    e.preventDefault(); const b=e.submitter; b.disabled=true;
    try { const feedback = {study_id:study?.study_id || '', role:$('feedbackRole').value, clarity:Number($('clarity').value), usefulness:Number($('usefulness').value), comment:$('comment').value,created_at:new Date().toISOString()}; browserStore.saveFeedback(feedback); if(!hostedDemo) await api('/api/feedback',feedback); $('feedbackStatus').textContent=hostedDemo?'Saved in this browser. Use Export tester feedback to share the record with the team.':'Thank you. Your feedback has been saved.'; $('feedbackForm').reset(); }
    catch(err) { $('feedbackStatus').textContent=err.message; } finally { b.disabled=false; }
  });
  $('exportFeedback').addEventListener('click', () => download('ConsumerSim_Tester_Feedback.json',JSON.stringify({provenance:'User-entered tool feedback, not independently verified',feedback:browserStore.feedback()},null,2),'application/json'));
  api('/api/playground/status').then(async s => {
    hostedDemo = !!s.public_demo;
    aiConfigured = !!s.gemini_configured;
    if(hostedDemo) {
      document.querySelector('[name="source"][value="example"]').checked=true;
      const companyRadio=document.querySelector('[name="source"][value="company_data"]');companyRadio.checked=false;companyRadio.disabled=true;companyRadio.closest('.source-card').hidden=true;
      $('uploadCard').hidden=true;
      const pricingLink=document.querySelector('.sidebar-bottom>a');pricingLink.textContent='Hosted demo · example perspectives';pricingLink.removeAttribute('href');
      const notice=document.createElement('p');notice.className='hosted-note';notice.textContent='Hosted demo: studies, interview notes, and tester feedback stay in this browser. Export a copy to share with your team. Private survey uploads are available in the local workspace.';$('view-studio').prepend(notice);
    }
    $('connectionDot').classList.add(s.gemini_configured?'ready':'offline');
    $('connectionStatus').textContent=s.gemini_configured?'AI key configured':'Interview planning available';
    if(s.gemini_configured) { $('planOnly').disabled=false;$('planOnly').checked=false;$('runStudy').innerHTML='Explore this idea <span>↗</span>'; }
    if(!s.gemini_configured) { $('methodTitle').textContent='Interview planning is available. AI analysis is not enabled.'; $('methodDetail').textContent='Create a plan for real customer interviews. Generated perspectives will be available when AI analysis is enabled.'; $('planOnly').checked=true;$('planOnly').disabled=true;$('runStudy').innerHTML='Create interview plan <span>→</span>'; }
    await Promise.all([loadVersions(),loadHistoryCount()]);
  }).catch(() => { $('connectionStatus').textContent='Server unavailable'; $('connectionDot').classList.add('offline'); notify('ConsumerSim could not load server data. Check the server connection and refresh.',true); });
})();
