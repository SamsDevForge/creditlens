'use strict';
const $ = (selector) => document.querySelector(selector);
const esc = (value) => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const paths = {
  grid:'<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/>',
  chart:'<path d="M4 3v17h17M8 15v-4m5 4V7m5 8V4"/>',
  list:'<path d="M9 6h12M9 12h12M9 18h12M3 6h1m-1 6h1m-1 6h1"/>',
  flag:'<path d="M5 21V3m0 1c5-5 9 5 15 0v10c-6 5-10-5-15 0"/>',
  compare:'<path d="M3 7h16m-4-4 4 4-4 4M21 17H5m4-4-4 4 4 4"/>',
  calculator:'<rect x="5" y="2" width="14" height="20" rx="2"/><path d="M8 6h8M8 11h1m6 0h1m-8 4h1m6 0h1m-8 4h1m6 0h1"/>',
  folder:'<path d="M3 6h6l2 2h10v11H3zM3 6V4h6l2 2h8v2"/>',
  book:'<path d="M12 5v16M3 3c4 0 6 0 9 2 3-2 5-2 9-2v15c-4 0-6 0-9 2-3-2-5-2-9-2z"/>',
  shield:'<path d="m12 2 9 4v6c0 5-9 10-9 10S3 17 3 12V6zM8 12l3 3 5-6"/>',
  play:'<path d="m8 4 12 8-12 8z"/>', plus:'<path d="M12 5v14M5 12h14"/>',
  file:'<path d="M14 2H5v20h14V7zM14 2v5h5M8 12h8m-8 5h6"/>',
  download:'<path d="M12 3v12m-4-4 4 4 4-4M4 16v5h16v-5"/>',
  print:'<path d="M7 8V2h10v6M7 17H3V8h18v9h-4M7 14h10v8H7zM17 11h1"/>',
  close:'<path d="m6 6 12 12M6 18 18 6"/>',
  upload:'<path d="M12 16V3m-5 5 5-5 5 5M4 15v6h16v-6"/>',
  check:'<path d="m5 12 4 4L20 5"/>',
  trend:'<path d="m3 17 6-6 4 4 8-11m-6 0h6v6"/>',
  arrowin:'<path d="M17 4v13H4m0-8v8h8"/>',
  arrowout:'<path d="M7 20V7h13m0 8V7h-8"/>',
  clock:'<circle cx="12" cy="12" r="9"/><path d="M12 7v6l4 2"/>'
};
const icon = name => '<svg class="icon" viewBox="0 0 24 24" aria-hidden="true">' + (paths[name] || paths.file) + '</svg>';
function icons(root=document){root.querySelectorAll('[data-icon]').forEach(el=>{el.innerHTML=icon(el.dataset.icon);});}
const state={view:'overview',items:[],report:null,capabilities:{},page:1,q:'',flagged:false,direction:'all',pendingDelete:null};
const titles={market:'Stock analyzer',overview:'Overview',cashflow:'Cash flow',transactions:'Transactions',anomalies:'Review queue',compare:'Compare statements',scenario:'Repayment scenario',library:'Statement library'};
let reportSequence=0,tableSequence=0,searchTimer;
function amount(value,compact=false,currency=state.report?.currency||'INR'){
  if(value===null||value===undefined||!Number.isFinite(Number(value)))return 'Unavailable';
  return new Intl.NumberFormat(currency==='INR'?'en-IN':'en-US',{style:'currency',currency,maximumFractionDigits:compact?1:0,...(compact?{notation:'compact'}:{})}).format(value);
}
const pct=(value)=>value===null?'Unavailable':Number(value).toFixed(1)+'%';
const month=(value)=>new Date(value+'-01T12:00:00').toLocaleDateString('en-US',{month:'short',year:'2-digit'});
const dateLabel=(value)=>new Date(value+'T12:00:00').toLocaleDateString('en-GB',{day:'numeric',month:'short',year:'numeric'});
function notify(message){$('#alert').textContent=message;$('#alert').classList.toggle('hidden',!message);}
async function api(path,options={}){
  const controller=new AbortController(),timeout=setTimeout(()=>controller.abort(),45000);
  try{
    const response=await fetch(path,{...options,headers:{'X-CreditLens-Request':'1',...(options.body && !(options.body instanceof FormData)?{'Content-Type':'application/json'}:{}),...options.headers},signal:controller.signal});
    const data=await response.json();
    if(response.status===403 && options.headers?.['X-Demo-Code'])demoCode='';
    if(!response.ok){
      const detail=typeof data.detail==='string'?data.detail:'Check the supplied fields and try again.';
      const err=new Error(detail);err.issues=data.issues||[];throw err;
    }
    return data;
  }catch(err){if(err.name==='AbortError')throw new Error('The request timed out. Your existing statements are unchanged.');throw err;}
  finally{clearTimeout(timeout);}
}
function emptyState(){
  return '<section class="empty-hero"><div class="empty-copy"><span class="eyebrow">YOUR NEXT REVIEW STARTS HERE</span><h2>Less noise.<br>More understanding.</h2><p>Bring your transaction statement. Get a connected view of cash flow, unusual entries and the evidence behind each number.</p><button class="button primary" data-action="import">'+icon('upload')+'Import your first statement</button></div><div class="empty-visual" aria-hidden="true"><div class="illustration-card"><span class="illustration-label">A CONNECTED VIEW OF CASH FLOW</span><div class="illustration-line"></div><div class="illustration-chart"><span></span><span></span><span></span><span></span><span></span><span></span></div><div class="illustration-caption">Your records. An explainable review.</div></div></div></section><div class="feature-grid"><article class="feature-card">'+icon('chart')+'<h3>Follow the money</h3><p>See inflows, outflows and net cash flow, all calculated from one consistent ledger.</p></article><article class="feature-card">'+icon('flag')+'<h3>Know what to review</h3><p>Trace potential duplicates and unusually large amounts to their original CSV rows.</p></article><article class="feature-card">'+icon('compare')+'<h3>Put changes in context</h3><p>Compare statements, explore a repayment scenario and export a complete report.</p></article></div><div class="welcome-note"><p>No API key needed for core analysis. Start with a clearly labelled example if you prefer.</p><button class="text-button" data-action="sample">'+icon('play')+'Explore sample workspace</button></div>';
}
function chart(months){
  const rows=months.slice(-12),w=600,h=245,left=53,right=15,top=12,bottom=35;
  const max=Math.max(1,...rows.flatMap(m=>[m.inflow,m.outflow])),unit=(w-left-right)/rows.length;
  let svg='<svg class="chart" viewBox="0 0 '+w+' '+h+'" role="img" aria-label="Monthly recorded inflows and outflows. Exact values are available in the monthly table.">';
  for(let i=0;i<5;i++){const y=top+(h-top-bottom)*i/4;svg+='<line class="gridline" x1="'+left+'" x2="'+(w-right)+'" y1="'+y+'" y2="'+y+'"/><text x="'+(left-9)+'" y="'+(y+3)+'" text-anchor="end">'+esc(amount(max*(1-i/4),true))+'</text>';}
  rows.forEach((m,i)=>{const x=left+i*unit+unit*.18,bw=unit*.27;[['inflow','bar-in'],['outflow','bar-out']].forEach(([key,cls],j)=>{const bh=m[key]/max*(h-top-bottom);svg+='<rect class="'+cls+'" x="'+(x+j*(bw+3))+'" y="'+(h-bottom-bh)+'" width="'+bw+'" height="'+bh+'" rx="2"><title>'+esc(month(m.month)+' '+key+': '+amount(m[key]))+'</title></rect>';});svg+='<text x="'+(left+i*unit+unit/2)+'" y="'+(h-10)+'" text-anchor="middle">'+esc(month(m.month))+'</text>';});
  return svg+'</svg>';
}
function metric(label,value,note,ico,cls=''){return '<article class="metric"><div class="metric-label">'+esc(label)+icon(ico)+'</div><div class="metric-value '+cls+'">'+esc(value)+'</div><div class="metric-foot">'+esc(note)+'</div></article>';}
function metrics(){
  const r=state.report,m=r.metrics;
  return '<div class="metrics">'+metric('Total inflow',amount(m.inflow,true),'Recorded money in','arrowin')+metric('Total outflow',amount(m.outflow,true),'Recorded money out','arrowout')+metric('Net cash flow',amount(m.net,true),'Inflow minus outflow','trend',m.net>=0?'positive':'negative')+metric('Observed months',r.quality.observed_months,r.quality.transaction_count.toLocaleString()+' transactions','clock')+'</div>';
}
function reviewCard(){
  const r=state.report,score=r.review.score,circ=251.33,offset=score===null?circ:circ*(1-score/100);
  return '<section class="panel review-panel"><div class="panel-header"><div><span class="eyebrow">THE EVIDENCE, WEIGHED</span><h2>Cash-flow review</h2></div>'+icon('shield')+'</div><div class="score-layout"><svg class="score-ring" viewBox="0 0 100 100" role="img" aria-label="Cash-flow indicator '+(score??'unavailable')+'"><circle cx="50" cy="50" r="40" fill="none" stroke="#dce9e0" stroke-width="7"/><circle cx="50" cy="50" r="40" fill="none" stroke="#5b8b6c" stroke-width="7" stroke-linecap="round" stroke-dasharray="'+circ+'" stroke-dashoffset="'+offset+'" transform="rotate(-90 50 50)"/><text x="50" y="49" text-anchor="middle">'+(score??'—')+'</text><text class="score-caption" x="50" y="64" text-anchor="middle">OUT OF 100</text></svg><div><div class="score-label">'+esc(r.review.label)+'</div><div class="score-description">An inspectable cash-flow indicator.<br>Every component is shown below.</div></div></div>'+r.review.components.map(c=>'<div class="component"><span>'+esc(c.name)+' · '+Math.round(c.weight*100)+'%</span><strong>'+(c.score===null?'Unavailable':esc(c.score)+'/100')+'</strong></div>').join('')+'<p class="panel-note">'+esc(r.review.note)+'</p><button class="text-button" data-action="method">View methodology</button></section>';
}
function queue(limit=4){
  const flags=state.report.flags.slice(0,limit);
  if(!flags.length)return '<div class="empty-state">'+icon('check')+'No rule-based flags in this statement.<p class="small">This is not evidence that every transaction is valid.</p></div>';
  return flags.map(f=>'<div class="queue-item"><div class="queue-symbol">'+icon('flag')+'</div><div class="queue-copy"><strong>'+esc(f.title)+'</strong><p>'+esc(f.detail)+'</p>'+(f.rows.length?'<p>Source CSV '+(f.rows.length===1?'row ':'rows ')+esc(f.rows.join(', '))+'</p>':'')+'</div><span class="queue-tag '+(f.severity==='review'?'review':'')+'">'+esc(f.severity==='attention'?'Attention':'Review')+'</span></div>').join('');
}
function quality(){
  const r=state.report,q=r.quality;
  return '<section class="panel"><div class="panel-header"><div><h2>Know your coverage</h2><p>Data quality stays separate from the review score.</p></div>'+icon('file')+'</div><div class="quality-row"><span>Source file</span><strong>'+esc(r.filename)+'</strong></div><div class="quality-row"><span>Valid transactions</span><strong>'+q.transaction_count.toLocaleString()+'</strong></div><div class="quality-row"><span>Missing months</span><strong>'+q.missing_months.length+'</strong></div><div class="quality-row"><span>Declared currency</span><strong>'+esc(r.currency)+'</strong></div><ul class="warning-list">'+q.warnings.map(w=>'<li>'+esc(w)+'</li>').join('')+'</ul></section>';
}
function overview(){
  const r=state.report;
  return metrics()+'<div class="grid two-col"><section class="panel"><div class="panel-header"><div><h2>Cash flow, in perspective</h2><p>Monthly recorded movement'+(r.monthly.length>12?' · latest 12 observed months':'')+'</p></div><div class="chart-legend"><span><i class="legend-in"></i>Inflow</span><span><i class="legend-out"></i>Outflow</span></div></div>'+chart(r.monthly)+'<div class="action-row"><span class="small">Missing months are excluded, not filled with zero.</span><button class="text-button" data-view="cashflow">Explore cash flow</button></div></section>'+reviewCard()+'</div><div class="grid two-col space-top"><section class="panel"><div class="panel-header"><div><h2>Your review queue</h2><p>'+r.flagged_transactions+' transactions flagged for a closer look</p></div><button class="text-button" data-view="anomalies">View all '+r.flags.length+'</button></div>'+queue(3)+'</section>'+quality()+'</div><section class="panel space-top"><div class="panel-header"><div><h2>Optional AI commentary</h2><p>The calculations above work independently of AI.</p></div>'+icon('book')+'</div><p class="small">Generate a short explanation by sharing aggregate statistics with Gemini. No company name, raw file, descriptions or individual transactions are sent. Provider usage may apply.</p><div class="narrative-actions"><label class="check-label"><input type="checkbox" id="ai-consent">I agree to share aggregate statistics</label><button id="narrative-button" class="button secondary" '+(!state.capabilities.ai_available?'disabled':'')+'>'+(state.capabilities.ai_available?'Generate commentary':'AI not configured')+'</button></div><div id="narrative-output" class="narrative-text" role="status"></div></section>';
}
function cashflow(){
  const r=state.report,max=Math.max(1,...r.categories.map(c=>c.outflow));
  return metrics()+'<div class="grid two-col"><section class="panel"><div class="panel-header"><div><h2>Monthly movement</h2><p>Inflows and outflows in '+esc(r.currency)+'</p></div></div>'+chart(r.monthly)+'<div class="table-wrap"><table><caption class="sr-only">Monthly cash flow values</caption><thead><tr><th>MONTH</th><th class="numeric">INFLOW</th><th class="numeric">OUTFLOW</th><th class="numeric">NET</th></tr></thead><tbody>'+r.monthly.map(m=>'<tr><td>'+esc(month(m.month))+'</td><td class="numeric">'+esc(amount(m.inflow))+'</td><td class="numeric">'+esc(amount(m.outflow))+'</td><td class="numeric '+(m.net>=0?'positive':'negative')+'">'+esc(amount(m.net))+'</td></tr>').join('')+'</tbody></table></div><h2 class="space-top">Recurring outflows</h2><p class="small">Similar monthly totals across at least three observed months. Potential commitments, not confirmed subscriptions.</p>'+((r.recurring||[]).slice(0,10).map(item=>'<div class="quality-row"><span>'+esc(item.description)+' · '+item.observed_months+' months</span><strong>'+esc(amount(item.monthly_average))+'/mo</strong></div>').join('')||'<p class="small">No recurring pattern meets the rule.</p>')+'</section><div><section class="panel"><div class="panel-header"><div><h2>Where the outflow went</h2><p>Categories supplied in the source statement</p></div></div>'+r.categories.slice(0,15).map(c=>'<div class="category-row"><div class="category-label"><span>'+esc(c.category)+'</span><strong>'+esc(amount(c.outflow))+'</strong></div><svg class="category-bar" viewBox="0 0 100 5" preserveAspectRatio="none" aria-hidden="true"><rect width="100" height="5" rx="2" fill="#edf3ef"/><rect width="'+(c.outflow/max*100)+'" height="5" rx="2" fill="#78a48d"/></svg></div>').join('')+'</section><div class="space-top">'+quality()+'</div></div></div>';
}
function transactionView(){
  return '<section class="panel"><div class="panel-header"><div><h2>The underlying transactions</h2><p>Normalized once · amounts retain their cash-flow direction</p></div><a class="text-button" href="/api/statements/'+encodeURIComponent(state.report.id)+'/export?format=csv" download>'+icon('download')+'Export CSV</a></div><div class="table-controls"><input id="transaction-search" type="search" maxlength="120" aria-label="Search transactions" placeholder="Search description, category or date" value="'+esc(state.q)+'"><label class="sr-only" for="direction-filter">Flow direction</label><select id="direction-filter"><option value="all">All directions</option><option value="inflow">Inflow only</option><option value="outflow">Outflow only</option></select><label class="check-label"><input type="checkbox" id="flagged-filter" '+(state.flagged?'checked':'')+'>Flagged only</label></div><div id="transaction-results" role="status"></div></section>';
}
async function loadTransactions(){
  const reportId=state.report?.id,seq=++tableSequence;if(!reportId||!$('#transaction-results'))return;
  const params=new URLSearchParams({q:state.q,flagged:state.flagged,direction:state.direction,page:state.page,per_page:25});
  try{
    const result=await api('/api/statements/'+encodeURIComponent(reportId)+'/transactions?'+params);
    if(seq!==tableSequence||!$('#transaction-results')||state.report?.id!==reportId)return;
    $('#transaction-results').innerHTML='<div class="table-wrap"><table><thead><tr><th>DATE</th><th>DESCRIPTION / CATEGORY</th><th class="numeric">AMOUNT</th><th>CSV ROW</th><th>REVIEW</th></tr></thead><tbody>'+result.items.map(t=>'<tr><td>'+esc(dateLabel(t.date))+'</td><td><strong>'+esc(t.description)+'</strong><br><span class="small">'+esc(t.category)+'</span></td><td class="numeric '+(t.amount>0?'positive':'')+'">'+esc(amount(t.amount))+'</td><td>'+t.row+'</td><td>'+t.flags.map(f=>'<span class="tag">'+esc(f)+'</span>').join('')+'</td></tr>').join('')+'</tbody></table>'+(result.total?'':'<div class="empty-state">No transactions match these filters.</div>')+'</div><div class="pagination"><span>'+result.total.toLocaleString()+' transactions · Page '+state.page+' of '+Math.max(1,Math.ceil(result.total/25))+'</span><div><button class="button secondary" data-page="-1" '+(state.page===1?'disabled':'')+'>Previous</button><button class="button secondary" data-page="1" '+(state.page*25>=result.total?'disabled':'')+'>Next</button></div></div>';
  }catch(err){notify(err.message);}
}
function comparisonView(){
  const options=state.items.filter(i=>i.id!==state.report.id);
  return '<section class="panel"><div class="panel-header"><div><h2>A fairer view of change</h2><p>Compare with another imported statement using averages per observed month.</p></div>'+icon('compare')+'</div>'+(options.length?'<form id="comparison-form"><label class="field">Baseline statement<select id="baseline-statement">'+options.map(i=>'<option value="'+esc(i.id)+'">'+esc(i.company)+' · '+esc(i.currency)+'</option>').join('')+'</select></label><button class="button primary" type="submit">Compare statements</button></form><div id="comparison-result" class="space-top" role="status"></div>':'<div class="empty-state">'+icon('compare')+'Import a second statement to compare.<p class="small">Use the same currency. Original records are never combined.</p><button class="button primary" data-action="import">Import baseline statement</button></div>')+'</section><section class="panel space-top prose"><h2>What this comparison can tell you</h2><p>Compare recorded inflow, outflow and net cash flow across two statements. Different statement lengths are normalized by observed month count. Missing months and partial boundary months still limit comparability.</p><p>No unverified industry averages, accounting margins or company facts are inferred from transaction descriptions.</p></section>';
}
function scenarioView(){
  return '<div class="grid equal"><section class="panel"><div class="panel-header"><div><h2>Explore a repayment scenario</h2><p>A fixed-rate illustration alongside observed cash flow</p></div>'+icon('calculator')+'</div><form id="scenario-form"><label class="field">Principal · '+esc(state.report.currency)+'<input name="principal" type="number" min="1" max="1000000000000" step=".01" required value="500000"></label><div class="form-row"><label class="field">Annual interest rate · %<input name="annual_rate" type="number" min="0" max="100" step=".01" required value="10"></label><label class="field">Term · months<input name="months" type="number" min="1" max="600" step="1" required value="36"></label></div><button class="button primary" type="submit">Calculate scenario</button></form><p class="small space-top">This illustration does not determine loan eligibility or affordability. Existing debt and other commitments are not represented by a transaction statement.</p></section><section class="panel"><div class="panel-header"><div><h2>Scenario result</h2><p>Results never change the original statement review.</p></div></div><div id="scenario-result" role="status"><div class="empty-state">'+icon('calculator')+'Adjust the inputs, then calculate.</div></div></section></div>';
}
function libraryView(){
  return '<section class="panel"><div class="panel-header"><div><h2>Your statement library</h2><p>Up to 20 statements · records expire 24 hours after import</p></div><button class="button secondary" data-action="import">'+icon('plus')+'Import</button></div><div class="table-wrap"><table><thead><tr><th>STATEMENT</th><th>PERIOD</th><th class="numeric">NET CASH FLOW</th><th>ACTIONS</th></tr></thead><tbody>'+state.items.map(i=>'<tr><td><strong>'+esc(i.company)+'</strong><br><span class="small">'+esc(i.filename)+'</span>'+(i.sample?' <span class="badge">SAMPLE</span>':'')+'</td><td>'+esc(dateLabel(i.period.start))+'<br><span class="small">'+esc(dateLabel(i.period.end))+'</span></td><td class="numeric">'+esc(amount(i.metrics.net,false,i.currency))+'</td><td><div class="library-actions"><button class="text-button" data-open="'+esc(i.id)+'">Open</button><button class="text-button" data-delete="'+esc(i.id)+'">Delete</button></div></td></tr>').join('')+'</tbody></table>'+(state.items.length?'':'<div class="empty-state">No statements in this workspace yet.</div>')+'</div></section>';
}
function render(){
  $('#breadcrumb').textContent=titles[state.view];$('#page-title').textContent=state.report||state.view==='library'?titles[state.view]:'A clearer financial picture.';
  $('#page-description').textContent=state.report?'A connected review of '+state.report.company+'.':'From statement to insight, with the evidence in view.';
  document.querySelectorAll('.nav-item[data-view]').forEach(el=>{el.classList.toggle('active',el.dataset.view===state.view);el.setAttribute('aria-current',el.dataset.view===state.view?'page':'false');});
  const marketOpen = state.view==='market';
  $('.header-actions').classList.toggle('hidden',marketOpen);
  $('#statement-bar').classList.toggle('hidden',!state.report || marketOpen);
  if(marketOpen){
    $('#page-title').textContent=titles.market;
    $('#page-description').textContent='Explore the latest minute-by-minute prices from Twelve Data.';
    $('#content').innerHTML=marketView();
    return;
  }
  $('#flag-count').textContent=state.report?.flags.length||0;
  if(state.report){$('#active-statement').innerHTML=state.items.map(i=>'<option value="'+esc(i.id)+'">'+esc(i.company)+'</option>').join('');$('#active-statement').value=state.report.id;$('#statement-period').textContent=dateLabel(state.report.period.start)+' – '+dateLabel(state.report.period.end);$('#sample-badge').classList.toggle('hidden',!state.report.sample);}
  const views={overview,cashflow,transactions:transactionView,anomalies:()=>'<section class="panel"><div class="panel-header"><div><h2>Follow the evidence</h2><p>'+state.report.flags.length+' rule-based observations · unusual does not mean fraudulent</p></div><button class="text-button" data-action="flagged">See flagged transactions</button></div>'+queue(100)+'<p class="small">Showing up to 100 observations. All flagged transactions remain searchable in Transactions and included in the JSON export.</p></section>',compare:comparisonView,scenario:scenarioView,library:libraryView};
  $('#content').innerHTML=state.view==='library'?libraryView():state.report?views[state.view]():emptyState();
  if(state.report&&state.view==='transactions'){$('#direction-filter').value=state.direction;loadTransactions();}
}
function navigate(view){if(!titles[view])return;state.view=view;notify('');render();}
async function refreshItems(){state.items=(await api('/api/statements')).items;}
async function openStatement(id,view=state.view){
  const seq=++reportSequence;
  try{const report=await api('/api/statements/'+encodeURIComponent(id));if(seq!==reportSequence)return;state.report=report;state.page=1;state.q='';state.flagged=false;state.direction='all';state.view=view;render();}
  catch(err){notify(err.message);}
}
async function sample(){
  const button=$('#sample-button');button.disabled=true;notify('');
  try{const report=await api('/api/sample',{method:'POST'});await refreshItems();state.report=report;navigate('overview');}
  catch(err){notify(err.message);}finally{button.disabled=false;}
}
function openImport(){$('#import-error').classList.add('hidden');$('#import-dialog').showModal();}
document.addEventListener('click',async event=>{
  const close=event.target.closest('[data-close]');if(close){$('#'+close.dataset.close).close();return;}
  const nav=event.target.closest('[data-view]');if(nav){navigate(nav.dataset.view);return;}
  const open=event.target.closest('[data-open]');if(open){await openStatement(open.dataset.open,'overview');return;}
  const del=event.target.closest('[data-delete]');if(del){state.pendingDelete=del.dataset.delete;$('#delete-dialog').showModal();return;}
  const pager=event.target.closest('[data-page]');if(pager){state.page+=Number(pager.dataset.page);loadTransactions();return;}
  const action=event.target.closest('[data-action]')?.dataset.action;
  if(action==='import')openImport();if(action==='sample')sample();if(action==='method')$('#method-dialog').showModal();
  if(action==='flagged'){state.flagged=true;navigate('transactions');}
});
$('#sample-button').addEventListener('click',sample);
$('#import-button').addEventListener('click',openImport);
$('#methodology-button').addEventListener('click',()=>$('#method-dialog').showModal());
$('#active-statement').addEventListener('change',event=>openStatement(event.target.value));
$('#export-button').addEventListener('click',()=>{if(state.report)window.location.assign('/api/statements/'+encodeURIComponent(state.report.id)+'/export');});
$('#print-button').addEventListener('click',()=>window.print());
$('#statement-file').addEventListener('change',event=>{$('#file-label').textContent=event.target.files[0]?.name||'Choose or drop a CSV file';});
const zone=$('#dropzone');zone.addEventListener('dragover',event=>{event.preventDefault();zone.classList.add('dragover');});zone.addEventListener('dragleave',()=>zone.classList.remove('dragover'));
zone.addEventListener('drop',event=>{event.preventDefault();zone.classList.remove('dragover');const files=event.dataTransfer.files;if(files.length){$('#statement-file').files=files;$('#file-label').textContent=files[0].name;}});
$('#import-form').addEventListener('submit',async event=>{
  event.preventDefault();const button=$('#submit-import'),error=$('#import-error');button.disabled=true;button.textContent='Validating statement…';error.classList.add('hidden');
  try{
    const form=new FormData(event.target),file=form.get('file');
    if(file.size>5*1024*1024)throw new Error('Maximum upload size is 5 MB.');
    const report=await api('/api/upload',{method:'POST',body:form});await refreshItems();state.report=report;state.page=1;state.q='';state.flagged=false;state.direction='all';$('#import-dialog').close();event.target.reset();$('#file-label').textContent='Choose or drop a CSV file';navigate('overview');
  }catch(err){error.innerHTML=esc(err.message)+(err.issues?.length?'<ul>'+err.issues.map(i=>'<li>Row '+i.row+': '+esc(i.message)+'</li>').join('')+'</ul>':'');error.classList.remove('hidden');}
  finally{button.disabled=false;button.textContent='Import & review';}
});
$('#confirm-delete').addEventListener('click',async()=>{
  const button=$('#confirm-delete');button.disabled=true;
  try{await api('/api/statements/'+encodeURIComponent(state.pendingDelete),{method:'DELETE'});if(state.report?.id===state.pendingDelete)state.report=null;await refreshItems();$('#delete-dialog').close();navigate('library');}
  catch(err){$('#delete-dialog').close();notify(err.message);}finally{button.disabled=false;state.pendingDelete=null;}
});
document.addEventListener('input',event=>{
  if(event.target.id==='transaction-search'){state.q=event.target.value;state.page=1;clearTimeout(searchTimer);searchTimer=setTimeout(loadTransactions,220);}
});
document.addEventListener('change',event=>{
  if(event.target.id==='direction-filter'){state.direction=event.target.value;state.page=1;loadTransactions();}
  if(event.target.id==='flagged-filter'){state.flagged=event.target.checked;state.page=1;loadTransactions();}
});
document.addEventListener('submit',async event=>{
  if(event.target.id==='comparison-form'){
    event.preventDefault();const output=$('#comparison-result');output.textContent='Comparing…';
    try{const c=await api('/api/compare?'+new URLSearchParams({current:state.report.id,baseline:$('#baseline-statement').value}));if(!output.isConnected)return;output.innerHTML='<p class="small">'+esc(c.basis)+'</p><div class="table-wrap"><table><thead><tr><th>MONTHLY AVERAGE</th><th class="numeric">CURRENT</th><th class="numeric">BASELINE</th><th class="numeric">CHANGE</th></tr></thead><tbody>'+c.rows.map(row=>'<tr><td>'+esc(row.metric)+'</td><td class="numeric">'+esc(amount(row.current))+'</td><td class="numeric">'+esc(amount(row.baseline))+'</td><td class="numeric">'+esc(pct(row.change_pct))+'</td></tr>').join('')+'</tbody></table></div><p class="small space-top">'+esc(c.note)+'</p>';}
    catch(err){output.textContent=err.message;}
  }
  if(event.target.id==='scenario-form'){
    event.preventDefault();const output=$('#scenario-result'),values=Object.fromEntries([...new FormData(event.target)].map(([k,v])=>[k,Number(v)]));
    try{const r=await api('/api/statements/'+encodeURIComponent(state.report.id)+'/scenario',{method:'POST',body:JSON.stringify(values)});if(!output.isConnected)return;output.innerHTML=metric('Monthly payment',amount(r.monthly_payment),'Level payment · excludes fees','calculator')+metric('Observed monthly net',amount(r.observed_monthly_surplus),'Average per observed month','chart')+metric('Net after illustrated payment',amount(r.remaining_after_payment),'Not a disposable-income estimate','trend',r.remaining_after_payment<0?'negative':'positive')+'<p class="small">Total illustrated interest: '+esc(amount(r.total_interest))+'</p><p class="small">'+esc(r.note)+'</p>';}
    catch(err){output.textContent=err.message;}
  }
});
document.addEventListener('click',async event=>{
  if(!event.target.closest('#narrative-button'))return;
  if(!$('#ai-consent').checked){$('#narrative-output').textContent='Please confirm sharing aggregate statistics first.';return;}
  const access=await demoHeaders();
  if(!access){$('#narrative-output').textContent='Commentary canceled. Select Generate commentary to try again.';return;}
  const button=$('#narrative-button'),output=$('#narrative-output');button.disabled=true;output.textContent='Generating optional commentary…';
  try{const result=await api('/api/statements/'+encodeURIComponent(state.report.id)+'/narrative',{method:'POST',headers:access,body:JSON.stringify({consent:true})});output.textContent=result.text+'\n\nAI-generated commentary · '+result.provider+' · Verify against the source metrics.';}
  catch(err){output.textContent=err.message;}finally{button.disabled=false;}
});
async function boot(){
  icons();render();
  try{
    state.capabilities=await api('/api/capabilities');
    await refreshItems();
    if(state.view==='market')return;
    if(state.items.length)await openStatement(state.items[0].id);else render();
  }
  catch(err){notify('Could not reach the workspace server. '+err.message);}
}
function setupSidebar(){
  const toggle = $('#sidebar-toggle');
  const sidebar = $('#workspace-sidebar');
  const compact = matchMedia('(max-width: 950px)');
  const key = () => compact.matches ? 'creditlens.sidebar.mobile' : 'creditlens.sidebar.desktop';
  function setExpanded(expanded){
    sidebar.hidden = !expanded;
    toggle.setAttribute('aria-expanded', String(expanded));
    toggle.title = expanded ? 'Collapse sidebar' : 'Expand sidebar';
    toggle.setAttribute('aria-label', toggle.title);
  }
  function restore(){
    let saved;
    try { saved = localStorage.getItem(key()); } catch { /* Storage is optional. */ }
    setExpanded(saved == null ? !compact.matches : saved === 'open');
  }
  toggle.addEventListener('click', () => {
    setExpanded(sidebar.hidden);
    try { localStorage.setItem(key(), sidebar.hidden ? 'closed' : 'open'); } catch { /* Session only. */ }
  });
  compact.addEventListener('change', restore);
  restore();
}
let demoCode='';
if(location.hash==='#stocks')state.view='market';
setupSidebar();
boot();

const accessDialog=$('#access-dialog');
$('#access-form').addEventListener('submit',event=>{
  event.preventDefault();
  demoCode=$('#access-code').value.trim();
  accessDialog.close();
});
async function demoHeaders(){
  if(state.capabilities.demo_locked===false)return {};
  if(!demoCode){
    await new Promise(resolve=>{
      accessDialog.addEventListener('close',resolve,{once:true});
      accessDialog.showModal();
    });
    $('#access-form').reset();
  }
  return demoCode?{'X-Demo-Code':demoCode}:null;
}
function marketView(){
  return '<section class="panel"><div class="panel-header"><div><h2>Look up a stock</h2><p>Private feed · Enter a US ticker such as AAPL, MSFT or NVDA.</p></div></div>'+
    '<form id="stock-search"><input aria-label="Ticker symbol" required maxlength="15" value="AAPL" autocomplete="off"><button class="button primary">Analyze stock</button></form>'+
    '<p class="small space-top">Each lookup requests the latest 60 one-minute bars. Refresh manually for a new snapshot. Closed markets show the last available session.</p></section>'+
    '<div id="stock-result" class="space-top" role="status"></div>';
}
function drawStock(data){
  const points=data.points,values=points.map(p=>p.price);
  const low=Math.min(...values),high=Math.max(...values),last=values.at(-1);
  const change=(last/values[0]-1)*100;
  const format=n=>new Intl.NumberFormat('en-US',{style:'currency',currency:data.currency,maximumFractionDigits:4}).format(n);
  const coords=values.map((v,i)=>[10+780*i/Math.max(1,values.length-1),high===low?110:205-190*(v-low)/(high-low)]);
  const tone=change<0?'var(--danger)':'var(--green)';
  const chart='<svg viewBox="0 0 800 220" width="100%" role="img" aria-label="One-minute closing prices">'+
    '<path d="M10 15H790 M10 110H790 M10 205H790" stroke="var(--line)"/>'+
    '<polyline fill="none" stroke="'+tone+'" stroke-width="3" stroke-linejoin="round" points="'+coords.join(' ')+'"/>'+
    coords.map(([x,y],i)=>'<circle cx="'+x+'" cy="'+y+'" r="'+(i===coords.length-1?5:3)+'" fill="'+tone+'"><title>'+esc(points[i].time+' UTC · '+format(values[i]))+'</title></circle>').join('')+'</svg>';
  return '<div class="metrics">'+metric('Latest close',format(last),data.currency,'trend')+
    metric('Window change',(change>0?'+':'')+change.toFixed(2)+'%',values.length+' one-minute bars','chart',change<0?'negative':'positive')+
    metric('Lowest close',format(low),'Selected window','list')+metric('Highest close',format(high),'Selected window','grid')+
    '</div><section class="panel space-top"><h2>'+esc(data.symbol+' · '+data.exchange)+'</h2><p class="small">Twelve Data · '+esc(points[0].time+' – '+points.at(-1).time)+' UTC</p>'+chart+
    '<p class="small">One-minute closes in trading order. Gaps between sessions are compressed. Coverage and delays depend on the exchange and subscription.</p></section>';
}
document.addEventListener('submit',async event=>{
  if(event.target.id!=='stock-search')return;
  event.preventDefault();
  const form=event.target,output=$('#stock-result'),button=form.querySelector('button');
  const symbol=form.querySelector('input').value.trim().toUpperCase();
  if(!/^[A-Z][A-Z0-9.-]{0,14}$/.test(symbol)){output.textContent='Enter a valid ticker symbol.';return;}
  const headers=await demoHeaders();
  if(!headers){output.textContent='Lookup canceled. Select Analyze stock to enter your demo code.';return;}
  button.disabled=true;output.textContent='Requesting prices from Twelve Data…';
  try{
    const data=await api('/api/market?symbol='+encodeURIComponent(symbol),{method:'POST',headers});
    output.innerHTML=drawStock(data);
  }catch(err){output.textContent=err.message;}
  finally{button.disabled=false;}
});
