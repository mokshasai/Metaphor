/* ConsumerSim Web Studio — native JavaScript, no tracking, no frontend frameworks.
   All metrics and decisions are calculated on the Python server from uploaded data.
   The homepage hero contains a purely illustrative concept card, no survey records. */
(() => {
  'use strict';
  const $ = (id) => document.getElementById(id);
  const qsa = (selector) => Array.from(document.querySelectorAll(selector));
  let activeVersion = null;
  let activeMeta = null;
  let lastRun = null;
  let versions = [];

  function safe(v) {return String(v === null || v === undefined ? '' : v).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));}
  function number(v, d = 1) {return (v === null || v === undefined || !Number.isFinite(Number(v))) ? 'Not estimated' : Number(v).toFixed(d);}
  const fmtInt = (v) => (Number(v) || 0).toLocaleString();
  async function api(path, options = {}) {
    let response;
    try { response = await fetch(path, options); }
    catch(e) { throw new Error('Cannot reach the ConsumerSim server. Check that run_web.py is running.'); }
    const ct = response.headers.get('content-type') || '';
    const data = ct.includes('application/json') ? await response.json() : await response.text();
    if (!response.ok) {throw new Error(typeof data === 'object' ? String(data.detail || 'Request failed') : data.slice(0,200));}
    return data;
  }
  const jsonReq = (data) => ({method:'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify(data)});
  function toast(message, error = false) {const el=$('toast'); el.textContent=message; el.hidden=false;el.classList.toggle('error',error);el.scrollIntoView({block:'nearest',behavior:'smooth'});}
  function showStep(name) {
    ['data','scenario','results'].forEach(s=>{$('pane-'+s).classList.toggle('active',s===name);});
    qsa('.step-nav').forEach(b=>b.classList.toggle('active',b.dataset.step===name));
    $('toast').hidden=true;
    $('studio').scrollIntoView({behavior:'smooth',block:'start'});
  }
  qsa('.step-nav').forEach(b=>b.addEventListener('click',()=>showStep(b.dataset.step)));
  qsa('[data-goto]').forEach(b=>b.addEventListener('click',()=>showStep(b.dataset.goto)));
  $('navMobile').addEventListener('click',()=>document.querySelector('.nav-links').classList.toggle('mobile-open'));

  async function refreshVersions() {
    const result=await api('/api/versions');
    versions=result.versions || [];
    const picker=$('versionSelect');
    picker.innerHTML=versions.length ? '<option value="">Choose a saved version…</option>'+versions.map(v=>`<option value="${safe(v.version_id)}">${safe(v.original_filename)} · ${fmtInt(v.response_count)} records · ${safe(v.created_at_utc.slice(0,10))}</option>`).join('') : '<option value="">No saved datasets yet</option>';
    $('versionMeta').textContent = versions.length ? `${versions.length} locally saved version${versions.length===1?'':'s'} are available. Each import creates a separate snapshot.` : 'You have not imported data yet. Upload your first survey export to begin.';
    $('loadVersionButton').disabled=true;
  }
  $('versionSelect').addEventListener('change',e=>{
    const v=versions.find(v=>v.version_id===e.target.value);
    $('loadVersionButton').disabled=!v;
    $('versionMeta').textContent=v ? `Imported ${new Date(v.created_at_utc).toLocaleString()} · ${fmtInt(v.response_count)} profiles · ${v.synthetic?'Synthetic bootstrap population':'Survey responses'} · ${v.version_id}` : 'Select a saved dataset to inspect.';
  });
  $('loadVersionButton').addEventListener('click',async()=>{
    const id=$('versionSelect').value;
    if(!id)return;
    await openVersion(id);
  });
  $('datasetFile').addEventListener('change',e=>setSelectedFile(e.target.files?.[0]));
  function setSelectedFile(file) {
    $('uploadName').textContent=file ? file.name : 'Drop a file here or click to browse';
    $('uploadButton').disabled=!file;
    if(file && file.size>20*1024*1024){$('uploadButton').disabled=true;toast('Selected file exceeds 20 MB.',true);}
  }
  const dz=$('dropzone');
  ['dragenter','dragover'].forEach(evt=>dz.addEventListener(evt,e=>{e.preventDefault();dz.classList.add('over');}));
  ['dragleave','drop'].forEach(evt=>dz.addEventListener(evt,e=>{e.preventDefault();dz.classList.remove('over');}));
  dz.addEventListener('drop',e=>{
    if(e.dataTransfer?.files?.length){const f=e.dataTransfer.files[0]; const dt=new DataTransfer();dt.items.add(f);$('datasetFile').files=dt.files;setSelectedFile(f);}
  });
  $('uploadButton').addEventListener('click',async()=>{
    const f=$('datasetFile').files[0];if(!f)return;
    const b=$('uploadButton');b.disabled=true;b.textContent='Cleaning and saving…';
    try{
      const data=new FormData();data.append('file',f,f.name);
      const meta=await api('/api/versions',{method:'POST',body:data});
      await refreshVersions();await openVersion(meta.version_id);
    }catch(e){toast(e.message,true);}finally{b.textContent='Save new version & open ↗';b.disabled=false;}
  });
  async function openVersion(id) {
    try{
      const v=await api('/api/versions/'+encodeURIComponent(id));
      activeVersion=id; activeMeta=v.metadata; lastRun=null;
      $('statusDot').classList.add('on');
      $('activeStatus').textContent=`${fmtInt(v.count)} active profiles`;
      $('scenarioGate').hidden=true;$('scenarioForm').hidden=false;
      $('resultGate').hidden=false;$('resultContent').hidden=true;
      const p=v.metadata;
      const provenance=p.synthetic ? `<span class="dataset-warning">Synthetic bootstrap · ${fmtInt(p.independent_source_respondents)} original templates</span>` : '<span class="dataset-warning">Survey-based profiles</span>';
      $('activeDataset').hidden=false;
      $('activeDataset').innerHTML=`<strong>✓ Dataset active:</strong> ${safe(p.original_filename)} · ${fmtInt(v.count)} profile records · ${safe(id)}<br/>${provenance} ${p.warning?'<br/>'+safe(p.warning):''}`;
      $('personaGallery').hidden=false;
      $('personaGallery').innerHTML=`<h4>Meet a few of your customer personas</h4><p>These are evidence-based descriptions, not separate trained AI models.</p><div class="persona-grid">${(v.sample_personas||[]).slice(0,3).map(p=>`<div class="persona-mini"><span>◈ ${safe(p.agent_id)}</span><strong>${safe(p.title)}</strong><p>${safe(p.summary).slice(0,310)}${p.summary.length>310?'…':''}</p></div>`).join('')}</div>`;
      toast(`Dataset opened: ${fmtInt(v.count)} profiles. You can now configure a scenario.`);
      showStep('scenario');
    }catch(e){toast(e.message,true);}
  }

  function scenarioParams() { return {
    version_id: activeVersion,
    brand:$('brand').value,
    target_price_pct:+$('targetPrice').value,
    rival_price_pct:+$('rivalPrice').value,
    discretionary_squeeze_pct:+$('squeeze').value,
    commodity_cost_pct:+$('commodity').value,
    months:+$('months').value,
    reference_price:+$('refPrice').value,
    reduced_quantity_factor:+$('reducedFactor').value,
    target_category_share:+$('shareFactor').value,
    baseline_monthly_units_m:+$('companyUnits').value,
    net_revenue_per_unit:+$('unitRevenue').value,
    baseline_variable_cost_per_unit:+$('unitCost').value,
  };}
  const sliders=[['targetPrice','targetPriceVal',true],['rivalPrice','rivalPriceVal',true],['squeeze','squeezeVal',false],['commodity','commodityVal',true]];
  function updateQuestion(){const p=scenarioParams();$('scenarioQuestion').textContent=`If ${p.brand} changes prices by ${p.target_price_pct>0?'+':''}${p.target_price_pct}% while competitors shift ${p.rival_price_pct>0?'+':''}${p.rival_price_pct}%, what might customers do?`;}
  sliders.forEach(([id,val,signed])=>$(id).addEventListener('input',()=>{$(val).textContent=(`${signed && +$(id).value>0?'+':''}${$(id).value}%`);updateQuestion();}));
  ['brand','months'].forEach(id=>$(id).addEventListener('change',updateQuestion));
  $('scenarioForm').addEventListener('submit',async e=>{
    e.preventDefault();
    if(!activeVersion){showStep('data');return;}
    const b=$('runButton');b.disabled=true;b.textContent='Simulating…';
    try{
      lastRun=await api('/api/run',jsonReq(scenarioParams()));
      renderRun(lastRun);showStep('results');
    }catch(e){toast(e.message,true);}finally{b.disabled=false;b.textContent='Run simulation ↗';}
  });
  const outcomeColors={keep:'#46b696',switch:'#8f83ca',buy_less:'#e7ab83',stop:'#c97d78',uncertain:'#b5bdc2',outside_target:'#c5d3d4'};
  const labels={keep:'Keep buying',switch:'Switch',buy_less:'Buy less',stop:'Stop',uncertain:'Uncertain',outside_target:'Outside target'};
  function metric(label,value,desc){return `<div class="metric"><small>${safe(label)}</small><strong>${safe(value)}</strong><p>${safe(desc)}</p></div>`;}
  function renderRun(r){
    $('resultGate').hidden=true;$('resultContent').hidden=false;
    const month=r.monthly[r.monthly.length-1];const fin=r.finance[r.finance.length-1];
    const core=(r.panels||[]).find(p=>p.panel==='Core brand buyers');
    $('metricGrid').innerHTML=[
      metric('CORE CONSUMER PROFILES',fmtInt(core?.survey_profiles||0),'Survey profiles mentioning the target'),
      metric('PREDICTION COVERAGE',number(month.coverage_pct,0)+'%','Covered core profiles in this scenario'),
      metric('VOLUME SENSITIVITY',month.volume_delta_pct===null?'N/A':(month.volume_delta_pct>0?'+':'')+number(month.volume_delta_pct,1)+'%','Estimated change; covered cases only'),
      metric('REVENUE SENSITIVITY',fin.revenue_change_pct===null?'N/A':(fin.revenue_change_pct>0?'+':'')+number(fin.revenue_change_pct,1)+'%','Based on hypothetical company inputs'),
    ].join('');
    renderVolumeChart(r.monthly);
    renderResponses(r.outcomes);
    renderPanels(r.panels);
    $('financeGrid').innerHTML=[
      metric('BASELINE MONTHLY REVENUE',fin.revenue_before_m===null?'N/A':number(fin.revenue_before_m,2)+'M','Illustrative currency units'),
      metric('SCENARIO MONTHLY REVENUE',fin.revenue_after_m===null?'N/A':number(fin.revenue_after_m,2)+'M','Based on covered core-panel volume'),
      metric('CONTRIBUTION DELTA',fin.contribution_change_m===null?'N/A':(fin.contribution_change_m>0?'+':'')+number(fin.contribution_change_m,2)+'M','Change before company fixed costs'),
    ].join('');
    const needed=[];
    if(month.coverage_pct<70)needed.push('Which missing respondent details would improve coverage before making a pricing decision?');
    if(month.volume_delta_pct!==null && month.volume_delta_pct<-5)needed.push('Would customers actually switch or reduce purchases at this price? Test with a small real-world pilot.');
    if(r.assumptions.rival_price_pct>=r.assumptions.target_price_pct)needed.push('Are rival products really cheaper when competitors change prices too?');
    if(fin.revenue_change_pct!==null && fin.revenue_change_pct<0)needed.push('Could a smaller price increase protect revenue under the same spending squeeze?');
    if(!needed.length)needed.push('Which outcomes would a live customer test or transaction analysis confirm?');
    $('nextQuestions').innerHTML=`<div class="chart-title"><h4>Questions to validate next</h4><small>Your best next step is testing the assumptions with real buyers</small></div><ol>${needed.slice(0,3).map(t=>`<li>${safe(t)}</li>`).join('')}</ol>`;
    $('examplesTable').innerHTML=(r.examples||[]).map(x=>`<tr><td>${safe(x.agent_id)}</td><td>${safe(x.panel)}</td><td><strong>${safe(labels[x.choice]||x.choice)}</strong></td><td>${safe(x.reason)}</td></tr>`).join('')||'<tr><td colspan="4">No examples available.</td></tr>';
  }
  function renderVolumeChart(rows){
    const values=rows.map(r=>r.volume_delta_pct);
    if(!values.some(x=>x!==null)){$('volumeChart').innerHTML='<div class="empty-state" style="min-height:185px"><h4>Not estimated</h4><p>No core profiles had enough information for the volume calculation.</p></div>';return;}
    const w=570,h=230,left=45,right=13,top=16,bottom=30;
    const finite=values.filter(x=>x!==null).map(Number);
    const lo=Math.min(-5,Math.floor(Math.min(...finite,0)/10)*10),hi=Math.max(5,Math.ceil(Math.max(...finite,0)/10)*10);
    const x=i=>left+(rows.length===1?(w-left-right)/2:i*(w-left-right)/(rows.length-1));
    const y=v=>top+(hi-v)*(h-top-bottom)/(hi-lo);
    const pts=rows.filter(r=>r.volume_delta_pct!==null).map(r=>({x:x(rows.indexOf(r)),y:y(r.volume_delta_pct)}));
    let grid='';for(let i=0;i<=4;i++){let v=lo+(hi-lo)*i/4;let yy=y(v);grid+=`<line class="plot-grid" x1="${left}" y1="${yy}" x2="${w-right}" y2="${yy}"/><text class="axis-label" x="${left-6}" y="${yy+4}" text-anchor="end">${v.toFixed(0)}%</text>`;}
    const line=pts.map((p,i)=>`${i?'L':'M'}${p.x},${p.y}`).join(' ');
    const area=pts.length>0?line+` L${pts[pts.length-1].x},${h-bottom} L${pts[0].x},${h-bottom} Z`:'';
    const labels=rows.map((r,i)=>`<text class="axis-label" text-anchor="middle" x="${x(i)}" y="${h-7}">${r.month}</text>`).join('');
    const dots=pts.map(p=>`<circle cx="${p.x}" cy="${p.y}" r="4.5" fill="#308973" stroke="#fff" stroke-width="2"/>`).join('');
    $('volumeChart').innerHTML=`<svg viewBox="0 0 ${w} ${h}" class="chart-svg" role="img" aria-label="Estimated target-brand volume change by simulated month">${grid}<path class="plot-area" d="${area}"/><path class="line-plot" d="${line}"/>${dots}${labels}</svg>`;
  }
  function renderResponses(rows){
    // Show the *core panel* separately; otherwise the outside-target count dominates the chart.
    const core=rows.filter(r=>r.panel==='Core brand buyers' && r.choice!=='outside_target');
    const total=core.reduce((s,r)=>s+Number(r.scenario_weight||0),0);
    if(!total){$('responseChart').innerHTML='<div style="color:#81958f;font-size:13px">No identifiable core buyers in this dataset for the selected brand.</div>';return;}
    const order=['keep','switch','buy_less','stop','uncertain'];
    $('responseChart').innerHTML=`<div class="response-bar" aria-label="Weighted reaction distribution">${order.map(k=>{const n=core.filter(r=>r.choice===k).reduce((s,r)=>s+Number(r.scenario_weight),0);return `<span title="${safe(labels[k])}: ${Math.round(n/total*100)}%" style="width:${n/total*100}%;background:${outcomeColors[k]}"></span>`;}).join('')}</div><div class="response-legend">${order.map(k=>{const n=core.filter(r=>r.choice===k).reduce((s,r)=>s+Number(r.scenario_weight),0);return `<div><span class="legend-color" style="background:${outcomeColors[k]}"></span>${labels[k]}<strong>${Math.round(n/total*100)}%</strong></div>`;}).join('')}</div><div style="font-size:10px;color:#96a49c">Percentages describe modeled outcomes in the core panel, not real consumer behavior.</div>`;
  }
  function renderPanels(panels){const mx=Math.max(1,...panels.map(p=>p.survey_profiles||0));$('panelRows').innerHTML=panels.map(p=>`<div class="panel-row"><label title="${safe(p.definition)}">${safe(p.panel)}</label><div class="panel-track"><span style="width:${Math.max(0,(p.survey_profiles||0)/mx*100)}%"></span></div><strong>${fmtInt(p.survey_profiles)}</strong></div>`).join('');}
  $('briefButton').addEventListener('click',()=>{if(lastRun)window.location.href='/api/runs/'+encodeURIComponent(lastRun.run_id)+'/brief';});

  let lastPlaygroundReport=null;
  document.querySelectorAll('.pg-preset').forEach(btn=>{
    btn.addEventListener('click',()=>{
      $('idea').value=btn.dataset.idea||'';
      $('pgAudience').value=btn.dataset.aud||'';
    });
  });
  api('/api/playground/status').then(s=>{
    if($('pgKeyStatus')) $('pgKeyStatus').textContent=s.gemini_configured?'✓ Gemini backend ready':'⚠ Set GOOGLE_API_KEY in .env on backend';
  }).catch(()=>{});

  $('aiForm').addEventListener('submit',async e=>{
    e.preventDefault();
    const src=$('pgSource').value;
    if(src==='company_data'&&!activeVersion){showStep('data');toast('Choose or upload a company dataset first, or switch Persona source to Synthetic / SocSci210.',true);return;}
    const b=$('aiButton');b.disabled=true;b.textContent='Simulating persona panel…';
    try{
      const r=await api('/api/playground/run',jsonReq({
        idea:$('idea').value,
        source:src,
        panel_size:+$('pgSize').value,
        target_audience:$('pgAudience').value,
        version_id:activeVersion||''
      }));
      lastPlaygroundReport=r;
      const s=r.sentiment_breakdown||{};
      $('aiResults').hidden=false;
      $('aiResults').innerHTML=`
        <div class="pg-summary">
          <div class="pg-head">
            <strong>Executive Playground Report (${safe(r.panel_meta?.source)} · ${fmtInt(r.panel_meta?.total_personas)} personas)</strong>
            <button type="button" id="pgExportBtn" class="btn btn-outline-dark" style="padding:7px 14px;font-size:12px">Download Report (.md) ↧</button>
          </div>
          <p>${safe(r.executive_summary)}</p>
          <div class="pg-bar">
            <span style="width:${s.adopt_pct||0}%;background:#36a07d"></span>
            <span style="width:${s.hesitant_pct||0}%;background:#a89fdf"></span>
            <span style="width:${s.reject_pct||0}%;background:#e89b89"></span>
          </div>
          <div class="pg-legend">
            <span>Adopt: <strong>${s.adopt_pct||0}%</strong></span>
            <span>Hesitant: <strong>${s.hesitant_pct||0}%</strong></span>
            <span>Reject: <strong>${s.reject_pct||0}%</strong></span>
          </div>
          <div class="pg-lists">
            <div><strong>Top Objections</strong><ul>${(r.top_objections||[]).map(x=>`<li>${safe(x)}</li>`).join('')}</ul></div>
            <div><strong>Next Validation Experiments</strong><ul>${(r.recommended_experiments||[]).map(x=>`<li>${safe(x)}</li>`).join('')}</ul></div>
          </div>
          <small class="pg-note">${safe(r.methodology_note)}</small>
        </div>
        ${(r.persona_reactions||[]).map(p=>`
          <div class="ai-reaction">
            <strong>${safe(p.persona_id)} · ${safe(p.segment)} · <span class="pg-stance ${safe(p.stance)}">${safe(p.stance)}</span></strong>
            <p>${safe(p.reaction)}</p>
            <p><em>Objection:</em> ${safe(p.key_objection)} · <em>Ask customer:</em> ${safe(p.validation_question)}</p>
          </div>
        `).join('')}
      `;
      $('pgExportBtn')?.addEventListener('click',()=>{
        if(!lastPlaygroundReport)return;
        const rep=lastPlaygroundReport;
        const sb=rep.sentiment_breakdown||{};
        const md=[
          `# ConsumerSim AI Playground Report`,
          `**Idea:** ${rep.idea}`,
          `**Source:** ${rep.panel_meta?.source} (${rep.panel_meta?.total_personas} personas)`,
          ``,
          `## Executive Summary`,
          rep.executive_summary,
          ``,
          `## Directional Sentiment`,
          `- Adopt: ${sb.adopt_pct}%`,
          `- Hesitant: ${sb.hesitant_pct}%`,
          `- Reject: ${sb.reject_pct}%`,
          ``,
          `## Top Objections`,
          ...(rep.top_objections||[]).map(x=>`- ${x}`),
          ``,
          `## Recommended Real-World Experiments`,
          ...(rep.recommended_experiments||[]).map(x=>`- ${x}`),
          ``,
          `> ${rep.methodology_note}`
        ].join('\n');
        const a=document.createElement('a');
        a.href=URL.createObjectURL(new Blob([md],{type:'text/markdown;charset=utf-8'}));
        a.download='ConsumerSim_Playground_Report.md';
        a.click();
      });
    }catch(err){$('aiResults').hidden=false;$('aiResults').innerHTML=`<div class="ai-reaction" style="border-left:3px solid #b94a3e"><strong style="color:#b94a3e">Error</strong><p>${safe(err.message)}</p></div>`;toast(err.message,true);}finally{b.disabled=false;b.textContent='Run AI Playground ↗';}
  });
  ['clarity','usefulness'].forEach(id=>$(id).addEventListener('input',()=>$(id+'Val').textContent=$(id).value));
  $('feedbackForm').addEventListener('submit',async e=>{
    e.preventDefault();
    if(!activeVersion){showStep('data');toast('Select a dataset first.',true);return;}
    try{
      await api('/api/feedback',jsonReq({version_id:activeVersion,role:$('feedbackRole').value,clarity:+$('clarity').value,usefulness:+$('usefulness').value,comment:$('comment').value}));
      $('feedbackStatus').textContent='Thanks—your feedback was stored on this server.';
      $('comment').value='';
    }catch(err){$('feedbackStatus').textContent=err.message;}
  });
  refreshVersions().catch(err=>toast(err.message,true));
  updateQuestion();
})();
