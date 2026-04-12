/* ================================================================
   CreditLens — app.js (v2 — JSON-driven)
   Frontend logic: modals, upload, API calls, JSON→UI rendering
   ================================================================ */

'use strict';

// ================================================================
// CONFIG
// ================================================================
const API_BASE = '';

// ================================================================
// STATE
// ================================================================
let state = {
  uploadedFile: null,
  fileId: null,
  fileType: null,
  chart: null,
};

// ================================================================
// DOM HELPERS
// ================================================================
const $ = (sel) => document.querySelector(sel);
const $$ = (sel) => document.querySelectorAll(sel);

function show(el) {
  if (typeof el === 'string') el = $(el);
  el?.classList.remove('hidden');
}
function hide(el) {
  if (typeof el === 'string') el = $(el);
  el?.classList.add('hidden');
}
function setText(sel, text) {
  const el = typeof sel === 'string' ? $(sel) : sel;
  if (el) el.textContent = text;
}
function setHTML(sel, html) {
  const el = typeof sel === 'string' ? $(sel) : sel;
  if (el) el.innerHTML = html;
}

// ================================================================
// MODAL SYSTEM
// ================================================================
function openModal(id) {
  const modal = $(`#${id}`);
  if (!modal) return;
  modal.classList.add('open');
  document.body.style.overflow = 'hidden';
  const closeBtn = modal.querySelector('.modal-close');
  closeBtn?.focus();
}

function closeModal(id) {
  const modal = $(`#${id}`);
  if (!modal) return;
  modal.classList.remove('open');
  document.body.style.overflow = '';
}

function initModals() {
  $('#nav-features')?.addEventListener('click', () => openModal('features-modal'));
  $('#nav-howitworks')?.addEventListener('click', () => openModal('howitworks-modal'));
  $('#nav-about')?.addEventListener('click', () => openModal('about-modal'));

  $$('[data-close]').forEach((btn) => {
    btn.addEventListener('click', () => closeModal(btn.dataset.close));
  });

  $$('.modal-overlay').forEach((overlay) => {
    overlay.addEventListener('click', (e) => {
      if (e.target === overlay) closeModal(overlay.id);
    });
  });

  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
      $$('.modal-overlay.open').forEach((m) => closeModal(m.id));
    }
  });
}

// ================================================================
// NAVIGATION & SCROLLING
// ================================================================
function initNavigation() {
  $$('.route-link').forEach(link => {
    link.addEventListener('click', (e) => {
      e.preventDefault();
      const url = new URL(link.href, window.location.origin);
      navigate(url.pathname);
    });
  });

  window.addEventListener('popstate', () => {
    navigate(window.location.pathname, false);
  });

  $('#btn-get-started')?.addEventListener('click', () => navigate('/tools'));

  $('#btn-enter-system')?.addEventListener('click', () => cinematicToTools());

  $('#btn-signin')?.addEventListener('click', () => {
    alert('Sign In coming soon! Demo runs without authentication.');
  });

  // Initial routing
  navigate(window.location.pathname, false);
}

function navigate(path, push = true) {
  if (push && window.location.pathname !== path) {
    window.history.pushState({}, "", path);
  }
  
  $$('.page-view').forEach(view => {
    view.classList.remove('active');
    view.classList.add('hidden');
  });
  
  if (path === '/credit-analyzer') {
    const view = $('#view-credit-analyzer');
    view.classList.add('active');
    view.classList.remove('hidden');
  } else if (path === '/financial-analyzer') {
    const view = $('#view-financial-analyzer');
    view.classList.add('active');
    view.classList.remove('hidden');
  } else if (path === '/benchmark') {
    const view = $('#view-benchmark');
    view.classList.add('active');
    view.classList.remove('hidden');
  } else if (path === '/fraud-detection') {
    const view = $('#view-fraud-detection');
    view.classList.add('active');
    view.classList.remove('hidden');
  } else if (path === '/tools') {
    const view = $('#view-tools');
    view.classList.add('active');
    view.classList.remove('hidden');
    // Reset card states so animation replays cleanly each visit
    $$('.tool-page-card').forEach(c => c.classList.remove('ct-card-in'));
    setTimeout(() => $$('.tool-page-card').forEach(c => c.classList.add('ct-card-in')), 80);
  } else {
    const view = $('#view-home');
    view.classList.add('active');
    view.classList.remove('hidden');
  }
  window.scrollTo({ top: 0, behavior: 'smooth' });
}

// ================================================================
// FILE UPLOAD (DRAG & DROP)
// ================================================================
function initUpload() {
  // Zone 1: Credit Analyzer
  bindUploadZone('#upload-zone', '#file-input', '#btn-remove-file', '#file-display', '#file-name-text', '#file-size-text', false);
  
  // Zone 2: Financial Analyzer
  bindUploadZone('#fin-upload-zone', '#fin-file-input', '#fin-btn-remove-file', '#fin-file-display', '#fin-file-name-text', '#fin-file-size-text', true);

  // Zone 3: Fraud Detection
  bindUploadZone('#fd-upload-zone', '#fd-file-input', '#fd-btn-remove-file', '#fd-file-display', '#fd-file-name-text', '#fd-file-size-text', 'fd');
}

function bindUploadZone(zoneSel, inputSel, removeSel, displaySel, nameSel, sizeSel, isFin) {
  const zone = $(zoneSel);
  const input = $(inputSel);

  zone?.addEventListener('click', () => input?.click());
  zone?.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); input?.click(); }
  });

  input?.addEventListener('change', (e) => {
    if (e.target.files[0]) handleGenericFile(e.target.files[0], zoneSel, displaySel, nameSel, sizeSel, isFin);
  });

  zone?.addEventListener('dragover', (e) => { e.preventDefault(); zone.classList.add('drag-over'); });
  zone?.addEventListener('dragleave', () => zone.classList.remove('drag-over'));
  zone?.addEventListener('drop', (e) => {
    e.preventDefault(); zone.classList.remove('drag-over');
    if (e.dataTransfer.files[0]) handleGenericFile(e.dataTransfer.files[0], zoneSel, displaySel, nameSel, sizeSel, isFin);
  });

  $(removeSel)?.addEventListener('click', () => {
    if (isFin === 'fd') state.fdUploadedFile = null;
    else if (isFin) state.finUploadedFile = null;
    else state.uploadedFile = null;

    $(zoneSel)?.classList.remove('has-file');
    hide(displaySel);
    if (input) input.value = '';
  });
}

function handleGenericFile(file, zoneSel, displaySel, nameSel, sizeSel, isFin) {
  const ext = file.name.split('.').pop().toLowerCase();
  
  if (isFin === true && ext !== 'csv') {
    showError('Only CSV files are supported for Financial Analysis.', true);
    return;
  } else if (isFin === 'fd' && ext !== 'csv') {
    showFdError('Only CSV files are supported for Fraud Detection.');
    return;
  } else if (!isFin && !['pdf', 'csv'].includes(ext)) {
    showError('Only PDF and CSV files are supported.');
    return;
  }

  if (isFin === 'fd') state.fdUploadedFile = file;
  else if (isFin) state.finUploadedFile = file;
  else state.uploadedFile = file;

  $(zoneSel)?.classList.add('has-file');
  show(displaySel);
  setText(nameSel, file.name);
  setText(sizeSel, formatBytes(file.size));
}

function formatBytes(bytes) {
  if (bytes < 1024) return bytes + ' B';
  if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB';
  return (bytes / (1024 * 1024)).toFixed(1) + ' MB';
}

// ================================================================
// FORM VALIDATION & SUBMISSION
// ================================================================
function initForm() {
  $('#analysis-form')?.addEventListener('submit', async (e) => {
    e.preventDefault();
    clearError();
    if (!validateForm()) return;
    await runAnalysis();
  });

  $('#financial-form')?.addEventListener('submit', async (e) => {
    e.preventDefault();
    clearError(true);
    await runFinancialAnalysis();
  });

  $('#benchmark-form')?.addEventListener('submit', async (e) => {
    e.preventDefault();
    clearError('bm');
    await runBenchmarkAnalysis();
  });

  $('#btn-run-fraud')?.addEventListener('click', async () => {
    showFdError('');
    await runFraudDetection();
  });
}

function validateForm() {
  const company = $('#input-company')?.value.trim();
  const loan = $('#input-loan')?.value;

  if (!company) { showError('Please enter the company name.'); return false; }
  if (!loan || isNaN(loan) || Number(loan) <= 0) {
    showError('Please enter a valid loan amount.'); return false;
  }
  return true;
}

function showError(msg, context = false) {
  let sel = '#form-error';
  if (context === true)  sel = '#fin-form-error';
  if (context === 'bm')  sel = '#bm-form-error';
  const el = $(sel);
  if (!el) return;
  el.textContent = '⚠  ' + msg;
  show(el);
}
function clearError(context = false) {
  let sel = '#form-error';
  if (context === true)  sel = '#fin-form-error';
  if (context === 'bm')  sel = '#bm-form-error';
  hide(sel);
}

// ================================================================
// ANALYSIS ORCHESTRATION
// ================================================================
async function runAnalysis() {
  startLoading();

  try {
    let fileId = null;

    if (state.uploadedFile) {
      fileId = await uploadFile(state.uploadedFile);
    }
    setStep(1);
    await delay(600);

    setStep(2);
    const profile = getProfileData();
    const result = await analyzeCredit(fileId, profile);
    await delay(500);

    setStep(3);
    await delay(500);

    setStep(4);
    await delay(400);

    stopLoading();
    renderResults(result, profile.company_name);

  } catch (err) {
    stopLoading();
    show('#analysis-panel');
    showError(err.message || 'Analysis failed. Please try again.');
  }
}

async function runFinancialAnalysis() {
  startLoading('#fin-analysis-panel');

  try {
    if (!state.finUploadedFile) {
      showError('Please upload a CSV file to analyze.', true);
      stopLoading();
      return;
    }

    let fileId = await uploadFile(state.finUploadedFile);
    setStep(1);
    await delay(600);

    setStep(2);
    const result = await callFinancialAnalyzeApi(fileId);
    await delay(500);

    setStep(3);
    await delay(500);

    setStep(4);
    await delay(400);

    stopLoading();
    renderFinancialResults(result);

  } catch (err) {
    stopLoading();
    show('#fin-analysis-panel');
    showError(err.message || 'Analysis failed. Please try again.', true);
  }
}

async function callFinancialAnalyzeApi(fileId) {
  const res = await fetch(`${API_BASE}/api/analyze-financial`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ file_id: fileId }),
  });

  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || 'Analysis failed. Please check backend is running.');
  }

  return res.json();
}

function getProfileData() {
  return {
    company_name: $('#input-company')?.value.trim(),
    loan_amount: Number($('#input-loan')?.value),
  };
}

// ================================================================
// API CALLS
// ================================================================
async function uploadFile(file) {
  const formData = new FormData();
  formData.append('file', file);

  const res = await fetch(`${API_BASE}/api/upload`, {
    method: 'POST',
    body: formData,
  });

  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || 'File upload failed.');
  }

  const data = await res.json();
  return data.file_id;
}

async function analyzeCredit(fileId, profile) {
  const payload = { ...profile, file_id: fileId };

  const res = await fetch(`${API_BASE}/api/analyze`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });

  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    let msg = err.detail;
    if (Array.isArray(msg)) {
      msg = msg.map(m => `${m.loc[m.loc.length-1]}: ${m.msg}`).join(', ');
    }
    throw new Error(msg || 'Analysis failed. Please check backend is running.');
  }

  return res.json();
}

// ================================================================
// LOADING STATE
// ================================================================
const STEPS = ['lstep-1', 'lstep-2', 'lstep-3', 'lstep-4'];
const STEP_PROGRESS = [25, 50, 75, 100];

function startLoading(panelId = '#analysis-panel', overlayId = '#loading-overlay') {
  hide(panelId);
  show(overlayId);
  STEPS.forEach((id) => {
    const el = $(`#${id}`);
    el?.classList.remove('active', 'done');
    // Remove old check marks
    el?.querySelectorAll('.step-check').forEach(c => c.remove());
  });
  setProgress(0);
  setStep(0);
}

function setStep(index) {
  STEPS.forEach((id, i) => {
    const el = $(`#${id}`);
    if (!el) return;
    if (i < index) {
      el.classList.remove('active');
      el.classList.add('done');
      if (!el.querySelector('.step-check')) {
        const check = document.createElement('span');
        check.className = 'step-check';
        check.textContent = '✓';
        el.appendChild(check);
      }
    } else if (i === index) {
      el.classList.add('active');
      el.classList.remove('done');
    } else {
      el.classList.remove('active', 'done');
    }
  });
  setProgress(STEP_PROGRESS[index] || 0);
}

function setProgress(pct) {
  const bar = $('#progress-bar');
  if (bar) bar.style.width = pct + '%';
}

function stopLoading(overlayId = '#loading-overlay') {
  setStep(4);
  setTimeout(() => hide(overlayId), 300);
}

// ================================================================
// RESULTS RENDERING — FULLY JSON-DRIVEN
// ================================================================
function renderResults(data, companyName) {
  // ── Header ─────────────────────────────────────────────────
  setText('#result-company-name', companyName || 'Company');
  setText('#result-timestamp', 'Generated on ' + new Date().toLocaleString('en-IN', {
    dateStyle: 'medium', timeStyle: 'short'
  }));

  // ── Extract from JSON structure ─────────────────────────────
  const scores   = data.scores   || {};
  const summary  = data.summary  || {};
  const flags    = data.risk_flags || [];
  const insights = data.insights || {};
  const visual   = data.visual_data || {};
  const explanation = data.explanation || '';
  const orch     = data.orchestrator || {};

  const creditScore = scores.credit_score ?? 0;
  const trustScore  = scores.trust_score  ?? 0;
  const riskLevel   = (scores.risk_level  || 'Moderate').toLowerCase();

  // ── Summary Banner ──────────────────────────────────────────
  setText('#summary-headline', summary.headline || 'Analysis Complete');
  setText('#summary-decision', summary.decision || '');
  const banner = $('#summary-banner');
  if (banner) {
    banner.style.borderLeftColor = riskLevel === 'low' ? 'var(--green)' :
      riskLevel === 'high' ? 'var(--red)' : 'var(--primary)';
  }

  // ── Scores ──────────────────────────────────────────────────
  setText('#credit-score-num', creditScore);
  setText('#trust-score-num', trustScore);
  animateRing('credit-ring', creditScore, getScoreColor(creditScore));
  animateRing('trust-ring',  trustScore,  '#8B5CF6');

  // ── Risk Badge ──────────────────────────────────────────────
  const riskBadge = $('#risk-badge');
  if (riskBadge) {
    riskBadge.textContent = scores.risk_level || 'Moderate';
    riskBadge.className = 'risk-badge ' + riskLevel;
  }

  // Risk icon color
  const riskIcon = $('#risk-icon');
  if (riskIcon) {
    const colors = { low: 'var(--green)', moderate: 'var(--amber)', high: 'var(--red)' };
    riskIcon.style.color = colors[riskLevel] || 'var(--text-m)';
  }

  // ── Insights Cards ─────────────────────────────────────────
  if (insights.financial_health) {
    setText('#insight-financial-score', insights.financial_health.score + '/100');
    setText('#insight-financial-label', insights.financial_health.label || 'Financial Health');
  }
  if (insights.cashflow_stability) {
    setText('#insight-cashflow-score', insights.cashflow_stability.score + '/100');
    setText('#insight-cashflow-label', insights.cashflow_stability.label || 'Cash Flow');
  }
  if (insights.risk_profile) {
    setText('#insight-risk-score', insights.risk_profile.score + '/100');
    setText('#insight-risk-label', insights.risk_profile.label || 'Risk Profile');
  }

  // ── Risk Flags (severity-colored) ──────────────────────────
  const flagsList = $('#risk-flags-list');
  if (flagsList) {
    flagsList.innerHTML = '';
    if (flags.length === 0) {
      flagsList.innerHTML =
        '<li class="risk-flag-item low-flag"><span class="flag-dot"></span>No major risk flags detected.</li>';
    } else {
      flags.forEach((flag, i) => {
        const text     = typeof flag === 'string' ? flag : flag.text;
        const severity = typeof flag === 'string' ? classifySeverity(flag) : (flag.severity || 'medium');
        const li = document.createElement('li');
        li.className = `risk-flag-item ${severity}-flag`;
        li.style.animationDelay = `${i * 0.07}s`;
        li.innerHTML = `<span class="flag-dot"></span>${escapeHtml(text)}`;
        flagsList.appendChild(li);
      });
    }
  }

  // ── Explanation ─────────────────────────────────────────────
  setHTML('#explanation-text', explanation || 'No explanation available.');

  // ── LLM Financial Insights ──────────────────────────────────
  if (data.llm_analysis) {
    const llm = data.llm_analysis;
    setText('#llm-summary-text', llm.summary || '—');
    setText('#llm-trend', llm.trend || '—');
    setText('#llm-confidence', llm.confidence || '—');
    
    const keyList = $('#llm-key-insights');
    if (keyList) {
      keyList.innerHTML = '';
      (llm.key_insights || []).forEach(ki => {
        const li = document.createElement('li');
        li.textContent = ki;
        keyList.appendChild(li);
      });
    }

    const riskList = $('#llm-risk-flags');
    if (riskList) {
      riskList.innerHTML = '';
      (llm.risk_flags || []).forEach(rf => {
        const li = document.createElement('li');
        li.textContent = rf;
        riskList.appendChild(li);
      });
    }

    show('#llm-insights-card');
  } else {
    hide('#llm-insights-card');
  }

  // ── Cash Flow Chart ─────────────────────────────────────────
  const chartData = visual.cashflow_trend || data.chart_data;
  if (chartData) {
    renderChart(chartData);
    show('#chart-card');
  } else {
    hide('#chart-card');
  }

  // ── Orchestrator Notes ──────────────────────────────────────
  const orchGrid = $('#orchestrator-grid');
  if (orchGrid && Object.keys(orch).length > 0) {
    orchGrid.innerHTML = '';
    const items = [
      { label: 'Agents Used', value: Array.isArray(orch.agents_used) ? orch.agents_used.length + ' agents' : '—' },
      { label: 'Processing Time', value: orch.processing_time || '—' },
      { label: 'Data Sources', value: Array.isArray(orch.data_sources) ? orch.data_sources.join(', ') : '—' },
      { label: 'Confidence', value: capitalize(orch.confidence || '—') },
    ];
    items.forEach(item => {
      const div = document.createElement('div');
      div.className = 'orchestrator-item';
      div.innerHTML = `
        <div class="orchestrator-item-label">${item.label}</div>
        <div class="orchestrator-item-value">${item.value}</div>
      `;
      orchGrid.appendChild(div);
    });
    show('#orchestrator-card');
  } else {
    hide('#orchestrator-card');
  }

  // ── Show results ────────────────────────────────────────────
  show('#results-section');
  const resSec = document.getElementById('results-section');
  if (resSec) {
    window.scrollTo({ top: resSec.offsetTop - 80, behavior: 'smooth' });
  }

  setTimeout(triggerReveal, 100);

  // Bind action buttons (onclick to avoid duplicates)
  const newBtn = $('#btn-new-analysis');
  if (newBtn) newBtn.onclick = () => { hide('#results-section'); clearError(); removeOldUploadState(); };
  const dlBtn = $('#btn-download-report');
  if (dlBtn) dlBtn.onclick = () => downloadReport(data, companyName);
}

function renderFinancialResults(data) {
  setText('#fin-result-timestamp', 'Generated on ' + new Date().toLocaleString('en-IN', {
    dateStyle: 'medium', timeStyle: 'short'
  }));

  if (data.llm_analysis) {
    const llm = data.llm_analysis;
    setText('#fin-llm-summary-text', llm.summary || '—');
    setText('#fin-llm-trend', llm.trend || '—');
    setText('#fin-llm-confidence', llm.confidence || '—');
    
    const keyList = $('#fin-llm-key-insights');
    if (keyList) {
      keyList.innerHTML = '';
      (llm.key_insights || []).forEach(ki => {
        const li = document.createElement('li');
        li.textContent = ki;
        keyList.appendChild(li);
      });
    }

    const riskList = $('#fin-llm-risk-flags');
    if (riskList) {
      riskList.innerHTML = '';
      (llm.risk_flags || []).forEach(rf => {
        const li = document.createElement('li');
        li.textContent = rf;
        riskList.appendChild(li);
      });
    }
  }

  show('#fin-results-section');
  const finSec = document.getElementById('fin-results-section');
  if (finSec) {
    window.scrollTo({ top: finSec.offsetTop - 80, behavior: 'smooth' });
  }
  setTimeout(triggerReveal, 100);

  const newBtnFin = $('#btn-new-analysis-fin');
  if (newBtnFin) newBtnFin.onclick = () => { 
    hide('#fin-results-section'); 
    show('#fin-analysis-panel');
    clearError(true); 
  };
}

function removeOldUploadState() {
  state.uploadedFile = null;
  const zone = $('#upload-zone');
  zone?.classList.remove('has-file');
  hide('#file-display');
  const input = $('#file-input');
  if (input) input.value = '';
}

// ================================================================
// HELPERS
// ================================================================
function animateRing(id, score, color) {
  const ring = $(`#${id}`);
  if (!ring) return;
  const CIRC = 282.74;
  ring.style.stroke = color;
  ring.style.strokeDasharray = CIRC;
  ring.style.strokeDashoffset = CIRC;
  setTimeout(() => {
    const offset = CIRC - (CIRC * score) / 100;
    ring.style.strokeDashoffset = offset;
  }, 200);
}

function getScoreColor(score) {
  if (score >= 75) return '#10B981';
  if (score >= 55) return '#6366F1';
  if (score >= 35) return '#F59E0B';
  return '#EF4444';
}

function classifySeverity(flag) {
  const f = flag.toLowerCase();
  if (f.includes('critical') || f.includes('fraud') || f.includes('severe') || f.includes('cannot')) return 'high';
  if (f.includes('no major') || f.includes('no significant') || f.includes('acceptable')) return 'low';
  return 'medium';
}

function escapeHtml(str) {
  const div = document.createElement('div');
  div.textContent = str;
  return div.innerHTML;
}

function capitalize(s) {
  if (!s || s === '—') return s;
  return s.charAt(0).toUpperCase() + s.slice(1);
}

function renderChart(chartData) {
  const canvas = $('#cashflow-chart');
  if (!canvas) return;

  if (state.chart) { state.chart.destroy(); state.chart = null; }

  const ctx = canvas.getContext('2d');
  state.chart = new Chart(ctx, {
    type: 'bar',
    data: {
      labels: chartData.labels || [],
      datasets: [
        {
          label: 'Inflows',
          data: chartData.inflow || [],
          backgroundColor: 'rgba(99, 102, 241, 0.15)',
          borderColor: '#6366F1',
          borderWidth: 1.5,
          borderRadius: 6,
          borderSkipped: false,
        },
        {
          label: 'Outflows',
          data: (chartData.outflow || []).map((v) => -Math.abs(v)),
          backgroundColor: 'rgba(239, 68, 68, 0.10)',
          borderColor: '#EF4444',
          borderWidth: 1.5,
          borderRadius: 6,
          borderSkipped: false,
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: {
          labels: {
            font: { family: 'Inter', size: 12 },
            color: '#6B7280',
            boxWidth: 12,
            borderRadius: 4,
            usePointStyle: true,
            pointStyle: 'rect',
          },
        },
        tooltip: {
          backgroundColor: 'white',
          borderColor: '#E2E8F0',
          borderWidth: 1,
          titleColor: '#111827',
          bodyColor: '#6B7280',
          titleFont: { family: 'Inter', weight: '600' },
          bodyFont: { family: 'Inter' },
          padding: 12,
          callbacks: {
            label: (ctx) => {
              const val = Math.abs(ctx.raw);
              return ` ${ctx.dataset.label}: ₹${val.toLocaleString('en-IN')}`;
            },
          },
        },
      },
      scales: {
        x: {
          grid: { display: false },
          ticks: { font: { family: 'Inter', size: 11 }, color: '#9CA3AF' },
        },
        y: {
          grid: { color: 'rgba(0,0,0,0.04)', drawBorder: false },
          ticks: {
            font: { family: 'Inter', size: 11 },
            color: '#9CA3AF',
            callback: (v) => '₹' + Math.abs(v / 1000).toFixed(0) + 'K',
          },
        },
      },
    },
  });
}

// ================================================================
// SCROLL REVEAL
// ================================================================
function triggerReveal() {
  const observer = new IntersectionObserver((entries) => {
    entries.forEach((entry) => {
      if (entry.isIntersecting) {
        entry.target.classList.add('visible');
        observer.unobserve(entry.target);
      }
    });
  }, { threshold: 0.1 });

  $$('.reveal').forEach((el) => observer.observe(el));
}

// ================================================================
// RESET
// ================================================================
function resetApp() {
  hide('#results-section');
  hide('#fin-results-section');
  
  state.uploadedFile = null;
  state.finUploadedFile = null;
  
  $('#upload-zone')?.classList.remove('has-file');
  hide('#file-display');
  $('#fin-upload-zone')?.classList.remove('has-file');
  hide('#fin-file-display');
  
  $('#analysis-form')?.reset();
  $('#financial-form')?.reset();
  clearError();
  clearError(true);
  
  if (state.chart) { state.chart.destroy(); state.chart = null; }
  $$('.reveal').forEach((el) => el.classList.remove('visible'));
}

// ================================================================
// DOWNLOAD REPORT
// ================================================================
function downloadReport(data, company) {
  const now = new Date().toLocaleString('en-IN');
  const scores = data.scores || {};
  const flags = (data.risk_flags || []).map((f) => {
    const text = typeof f === 'string' ? f : f.text;
    return `  • ${text}`;
  }).join('\n');

  const content = `
CREDITLENS — CREDIT ANALYSIS REPORT
=====================================
Generated: ${now}
Company  : ${company}

SCORES
------
Credit Score : ${scores.credit_score ?? '—'} / 100
Trust Score  : ${scores.trust_score ?? '—'} / 100
Risk Level   : ${scores.risk_level ?? '—'}

RISK FLAGS
----------
${flags || '  No major risk flags detected.'}

ANALYSIS REPORT
---------------
${(data.explanation || '').replace(/<[^>]*>/g, '')}

=====================================
Generated by CreditLens · AI-Powered Credit Intelligence
`.trim();

  const blob = new Blob([content], { type: 'text/plain' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = `CreditLens_Report_${company.replace(/\s+/g, '_')}.txt`;
  a.click();
  URL.revokeObjectURL(url);
}

// ================================================================
// UTILITIES
// ================================================================
function delay(ms) {
  return new Promise((r) => setTimeout(r, ms));
}

// ================================================================
// BENCHMARK PAGE
// ================================================================
const BM_STEPS = ['blstep-1', 'blstep-2', 'blstep-3', 'blstep-4'];
const BM_PROGRESS = [25, 50, 75, 100];

function bmStartLoading() {
  hide('#bm-results-section');
  hide('#bm-panel');
  show('#bm-loading-overlay');
  BM_STEPS.forEach(id => {
    const el = $(`#${id}`);
    el?.classList.remove('active', 'done');
    el?.querySelectorAll('.step-check').forEach(c => c.remove());
  });
  bmSetStep(0);
}

function bmSetStep(index) {
  BM_STEPS.forEach((id, i) => {
    const el = $(`#${id}`);
    if (!el) return;
    if (i < index) {
      el.classList.remove('active');
      el.classList.add('done');
      if (!el.querySelector('.step-check')) {
        const check = document.createElement('span');
        check.className = 'step-check';
        check.textContent = '✓';
        el.appendChild(check);
      }
    } else if (i === index) {
      el.classList.add('active');
      el.classList.remove('done');
    } else {
      el.classList.remove('active', 'done');
    }
  });
  const bar = $('#bm-progress-bar');
  if (bar) bar.style.width = (BM_PROGRESS[index] || 0) + '%';
}

function bmStopLoading() {
  bmSetStep(4);
  setTimeout(() => hide('#bm-loading-overlay'), 300);
}

async function runBenchmarkAnalysis() {
  const company = $('#bm-input-company')?.value.trim();
  if (!company) {
    showError('Please enter a company name to run a benchmark.', 'bm');
    return;
  }

  bmStartLoading();

  try {
    bmSetStep(1);
    await delay(500);

    bmSetStep(2);
    const result = await callBenchmarkApi(company);
    await delay(500);

    bmSetStep(3);
    await delay(400);

    bmSetStep(4);
    await delay(300);

    bmStopLoading();
    renderBenchmarkResults(result, company);

  } catch (err) {
    bmStopLoading();
    show('#bm-panel');
    showError(err.message || 'Benchmark failed. Please check the company name and try again.', 'bm');
  }
}

async function callBenchmarkApi(company) {
  const payload = { company_name: company };

  const res = await fetch(`${API_BASE}/api/benchmark`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });

  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || 'Benchmark API failed. Please try again.');
  }

  return res.json();
}

function renderBenchmarkResults(data, companyInput) {
  const bm = data.benchmark || {};
  const metrics  = bm.metrics  || {};
  const summary  = bm.summary  || {};

  const companyName = bm.company_name || companyInput;

  // Header
  setText('#bm-result-company-name', companyName);
  setText('#bm-result-timestamp', 'Generated on ' + new Date().toLocaleString('en-IN', {
    dateStyle: 'medium', timeStyle: 'short'
  }));

  // Meta row
  setText('#bm-industry-name', bm.industry || '—');
  setText('#bm-data-source', bm.data_source || '—');
  setText('#bm-total-metrics', (summary.total_metrics || 0) + ' metrics');

  // Summary banner
  const overall = summary.overall || 'average';
  const bannerText = {
    above_average: '🟢 Strong Performance — Above Industry Average',
    below_average: '🔴 Underperforming — Below Industry Average',
    average:       '🟡 In Line With Industry Average',
  }[overall] || 'Benchmark Complete';

  const decisionText = {
    above_average: `${companyName} outperforms the industry on more metrics than it trails, indicating a competitive financial position.`,
    below_average: `${companyName} lags behind industry peers on key financial metrics. Closer scrutiny is advised before extending credit.`,
    average:       `${companyName} is broadly in line with industry peers. Specific metric deviations are highlighted below.`,
  }[overall] || '';

  setText('#bm-summary-headline', bannerText);
  setText('#bm-summary-decision', decisionText);

  const banner = $('#bm-summary-banner');
  if (banner) {
    banner.style.borderLeftColor =
      overall === 'above_average' ? 'var(--green)' :
      overall === 'below_average' ? 'var(--red)' : 'var(--amber)';
  }

  // Score blocks
  setText('#bm-count-better',  summary.better_count  ?? 0);
  setText('#bm-count-neutral', summary.neutral_count ?? 0);
  setText('#bm-count-worse',   summary.worse_count   ?? 0);

  // Metric cards
  const grid = $('#bm-metrics-grid');
  if (grid) {
    grid.innerHTML = '';
    const metricEntries = Object.entries(metrics);

    if (metricEntries.length === 0) {
      grid.innerHTML = '<p style="color:var(--text-b);font-size:14px;padding:12px 0">No comparable metrics found for this company.</p>';
    } else {
      metricEntries.forEach(([key, m], idx) => {
        const status    = m.status || 'neutral';
        const statusLbl = status === 'better' ? '▲ Better' : status === 'worse' ? '▼ Worse' : '≈ On Par';

        // Calculate bar widths (normalise to 0-100% scale)
        const cRaw  = parseFloat(m.company_raw)  || 0;
        const iRaw  = parseFloat(m.industry_raw) || 0;
        const maxV  = Math.max(Math.abs(cRaw), Math.abs(iRaw), 0.001);
        const cPct  = Math.min(100, Math.round(Math.abs(cRaw) / maxV * 100));
        const iPct  = Math.min(100, Math.round(Math.abs(iRaw) / maxV * 100));

        const barColor = status === 'better' ? 'var(--green)' : status === 'worse' ? 'var(--red)' : 'var(--amber)';

        const card = document.createElement('div');
        card.className = `bm-metric-card status-${status}`;
        card.style.animationDelay = `${idx * 0.07}s`;
        card.innerHTML = `
          <div class="bm-metric-info">
            <div class="bm-metric-name">${escapeHtml(m.label || key)}</div>
            <div class="bm-metric-desc">${escapeHtml(m.description || '')}</div>
            <div class="bm-bar-row">
              <div class="bm-bar-label-row"><span>Company</span><span>Industry Avg</span></div>
              <div class="bm-bar-track">
                <div class="bm-bar-fill" style="width:${cPct}%; background:${barColor};"></div>
              </div>
              <div class="bm-bar-track" style="margin-top:4px">
                <div class="bm-bar-fill" style="width:${iPct}%; background:var(--border-neutral); filter:contrast(1.4);"></div>
              </div>
            </div>
          </div>
          <div class="bm-value-col">
            <div class="bm-value-col-label">Company</div>
            <div class="bm-value-num bm-company-val">${escapeHtml(m.company || '—')}</div>
          </div>
          <div class="bm-value-col">
            <div class="bm-value-col-label">Industry Avg</div>
            <div class="bm-value-num bm-industry-val">${escapeHtml(m.industry_avg || '—')}</div>
          </div>
          <div>
            <span class="bm-status-badge ${status}">${statusLbl}</span>
          </div>
        `;
        grid.appendChild(card);
      });
    }
  }

  show('#bm-results-section');
  const bmSec = document.getElementById('bm-results-section');
  if (bmSec) {
    window.scrollTo({ top: bmSec.offsetTop - 80, behavior: 'smooth' });
  }
  setTimeout(triggerReveal, 100);

  const newBtn = $('#btn-new-benchmark');
  if (newBtn) newBtn.onclick = () => {
    hide('#bm-results-section');
    show('#bm-panel');
    clearError('bm');
    $('#bm-input-company').value = '';
  };
}

// ================================================================
// FRAUD DETECTION PAGE
// ================================================================
const FD_STEPS = ['fdstep-1', 'fdstep-2', 'fdstep-3', 'fdstep-4'];

function showFdError(msg) {
  const el = $('#fd-form-error');
  if (!el) return;
  if (!msg) { hide(el); return; }
  el.textContent = '⚠  ' + msg;
  show(el);
}

function fdStartLoading() {
  hide('#fd-results-section');
  hide('#fd-panel');
  hide('#fd-form-error');
  show('#fd-loading-overlay');
  FD_STEPS.forEach(id => {
    const el = $(`#${id}`);
    el?.classList.remove('active', 'done');
    el?.querySelectorAll('.step-check').forEach(c => c.remove());
  });
  fdSetStep(0);
}

function fdSetStep(index) {
  FD_STEPS.forEach((id, i) => {
    const el = $(`#${id}`);
    if (!el) return;
    if (i < index) {
      el.classList.remove('active');
      el.classList.add('done');
      if (!el.querySelector('.step-check')) {
        const check = document.createElement('span');
        check.className = 'step-check';
        check.textContent = '✓';
        el.appendChild(check);
      }
    } else if (i === index) {
      el.classList.add('active');
      el.classList.remove('done');
    } else {
      el.classList.remove('active', 'done');
    }
  });
  const bar = $('#fd-progress-bar');
  if (bar) bar.style.width = ([25, 50, 75, 100][index] || 0) + '%';
}

function fdStopLoading() {
  fdSetStep(4);
  setTimeout(() => hide('#fd-loading-overlay'), 300);
}

async function runFraudDetection() {
  if (!state.fdUploadedFile) {
    showFdError('Please upload a transaction CSV file first.');
    return;
  }

  fdStartLoading();

  try {
    fdSetStep(1);
    const fileId = await uploadFile(state.fdUploadedFile);
    await delay(400);

    fdSetStep(2);
    await delay(500);

    fdSetStep(3);
    const result = await callFraudDetectApi(fileId);
    await delay(400);

    fdSetStep(4);
    await delay(300);

    fdStopLoading();
    renderFraudResults(result);

  } catch (err) {
    fdStopLoading();
    show('#fd-panel');
    showFdError(err.message || 'Detection failed. Please check your CSV and try again.');
  }
}

async function callFraudDetectApi(fileId) {
  const res = await fetch(`${API_BASE}/api/fraud-detect`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ file_id: fileId }),
  });

  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || 'Fraud detection API failed.');
  }
  return res.json();
}

function renderFraudResults(data) {
  const fd = data.fraud_detection || {};
  const anomalies    = fd.anomalies       || [];
  const riskScore    = fd.risk_score      ?? 0;
  const riskLevel    = (fd.risk_level     || 'Low').toLowerCase();
  const methodSummary= fd.method_summary  || {};
  const stats        = fd.stats           || {};
  const total        = fd.total_transactions ?? 0;
  const anomalyCount = fd.anomaly_count   ?? 0;

  // Timestamp
  setText('#fd-result-timestamp', 'Generated on ' + new Date().toLocaleString('en-IN', {
    dateStyle: 'medium', timeStyle: 'short'
  }));

  // Risk badge
  const badge = $('#fd-risk-level-badge');
  if (badge) {
    badge.textContent = fd.risk_level || 'Low';
    badge.className = 'fd-risk-level-badge ' + riskLevel;
  }

  // Gauge animation
  const CIRC = 408.41;   // 2π × 65
  const gaugeFill = $('#fd-gauge-fill');
  if (gaugeFill) {
    gaugeFill.style.strokeDashoffset = CIRC;
    const gaugeColor =
      riskScore >= 70 ? '#EF4444' :
      riskScore >= 45 ? '#F97316' :
      riskScore >= 20 ? '#F59E0B' : '#10B981';
    gaugeFill.style.stroke = gaugeColor;
    setTimeout(() => {
      gaugeFill.style.strokeDashoffset = CIRC - (CIRC * riskScore) / 100;
    }, 200);
  }
  setText('#fd-risk-score-num', riskScore);

  // Stats strip
  setText('#fd-stat-total',     total.toLocaleString('en-IN'));
  setText('#fd-stat-anomalies', anomalyCount.toLocaleString('en-IN'));
  setText('#fd-stat-mean',      '₹' + (stats.mean_amount   ?? 0).toLocaleString('en-IN', { maximumFractionDigits: 0 }));
  setText('#fd-stat-volume',    '₹' + (stats.total_volume  ?? 0).toLocaleString('en-IN', { maximumFractionDigits: 0 }));

  // Method pills
  const pillsContainer = $('#fd-method-pills');
  if (pillsContainer) {
    pillsContainer.innerHTML = '';
    const entries = Object.entries(methodSummary);
    if (entries.length === 0) {
      const pill = document.createElement('span');
      pill.className = 'fd-method-pill fd-method-pill--none';
      pill.innerHTML = `No anomalies detected <span class="fd-method-pill-count">0</span>`;
      pillsContainer.appendChild(pill);
    } else {
      entries.forEach(([method, count]) => {
        const pill = document.createElement('span');
        pill.className = 'fd-method-pill';
        pill.innerHTML = `${escapeHtml(method)} <span class="fd-method-pill-count">${count}</span>`;
        pillsContainer.appendChild(pill);
      });
    }
  }

  // Anomaly list
  const listContainer = $('#fd-anomaly-list');
  if (listContainer) {
    listContainer.innerHTML = '';
    if (anomalies.length === 0) {
      listContainer.innerHTML = `
        <div class="fd-anomaly-empty">
          <svg width="40" height="40" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><polyline points="22 4 12 14.01 9 11.01"/>
          </svg>
          <div class="fd-anomaly-empty-msg">No suspicious transactions detected</div>
          <div class="fd-anomaly-empty-sub">Your transaction data appears clean based on all 7 detection methods.</div>
        </div>`;
    } else {
      anomalies.forEach((a, i) => {
        const sev = a.severity || 'low';
        const amtStr = a.amount != null
          ? '₹' + Math.abs(a.amount).toLocaleString('en-IN', { maximumFractionDigits: 0 })
          : '—';
        const rowLabel = a.row != null ? `Row ${a.row}` : 'Pattern';

        const div = document.createElement('div');
        div.className = `fd-anomaly-row severity-${sev}`;
        div.style.animationDelay = `${Math.min(i * 0.05, 0.6)}s`;
        div.innerHTML = `
          <div class="fd-anomaly-row-num">${escapeHtml(rowLabel)}</div>
          <div class="fd-anomaly-main">
            <div class="fd-anomaly-method">${escapeHtml(a.method || 'Unknown')}</div>
            <div class="fd-anomaly-desc">${escapeHtml(a.description || '—')}</div>
            ${a.detail ? `<div class="fd-anomaly-detail">${escapeHtml(a.detail)}</div>` : ''}
          </div>
          <div class="fd-anomaly-date">${escapeHtml(a.date || '—')}</div>
          <div class="fd-anomaly-amount">${amtStr}</div>
        `;
        listContainer.appendChild(div);
      });
    }
  }

  show('#fd-results-section');
  const fdSec = document.getElementById('fd-results-section');
  if (fdSec) {
    window.scrollTo({ top: fdSec.offsetTop - 80, behavior: 'smooth' });
  }
  setTimeout(triggerReveal, 100);

  const newBtn = $('#btn-new-fraud-detection');
  if (newBtn) newBtn.onclick = () => {
    hide('#fd-results-section');
    show('#fd-panel');
    showFdError('');
    state.fdUploadedFile = null;
    $('#fd-upload-zone')?.classList.remove('has-file');
    hide('#fd-file-display');
    const inp = $('#fd-file-input');
    if (inp) inp.value = '';
  };
}

function initFraudDetection() {
  // setup handled in initForm / initUpload
}

function initBenchmark() {
  // Nothing extra needed — form listener is in initForm()
}

// ================================================================
// CINEMATIC TRANSITION  (Home → /tools)
// ================================================================

/**
 * 6-step cinematic sequence:
 * STEP 1  0–100ms   : freeze UI, charge button
 * STEP 2  100–400ms : overlay dims + subtle blur
 * STEP 3  400–900ms : energy build (glow + light sweep)
 * STEP 4  900–1300ms: hero collapses (scale + fade)
 * STEP 5  1300–1480ms: near-black screen
 * STEP 6  1480ms+   : tools page fades in with staggered cards
 */
function cinematicToTools() {
  // Guard: prevent double-trigger
  if (document.body.classList.contains('ct-transitioning')) return;

  const overlay  = $('#ct-overlay');
  const sweep    = $('#ct-sweep');
  const blackout = $('#ct-blackout');
  const homeView = $('#view-home');
  const btn      = $('#btn-enter-system');

  // ── STEP 1: Freeze (0ms) ──────────────────────────────────────
  document.body.classList.add('ct-transitioning');
  overlay.classList.add('ct-active');
  btn?.classList.add('ct-charged');

  // ── STEP 2: Dark overlay + blur (100ms) ──────────────────────
  setTimeout(() => {
    overlay.style.background    = 'rgba(10, 12, 22, 0.38)';
    overlay.style.backdropFilter = 'blur(1.5px)';
    overlay.style.webkitBackdropFilter = 'blur(1.5px)';
  }, 100);

  // ── STEP 3: Energy build — glow + sweep (400ms) ───────────────
  setTimeout(() => {
    homeView.classList.add('ct-energy');
    sweep.classList.add('ct-sweeping');
  }, 400);

  // ── STEP 4: Hero collapse (900ms) ────────────────────────────
  setTimeout(() => {
    homeView.classList.add('ct-collapsing');
    overlay.style.background = 'rgba(10, 12, 22, 0.70)';
    overlay.style.backdropFilter = 'blur(4px)';
    overlay.style.webkitBackdropFilter = 'blur(4px)';
  }, 900);

  // ── STEP 5: Blackout (1300ms) ────────────────────────────────
  setTimeout(() => {
    blackout.classList.add('ct-black');
  }, 1280);

  // ── STEP 6: Reveal tools page (1480ms) ───────────────────────
  setTimeout(() => {
    // Reset home page state
    homeView.classList.remove('ct-energy', 'ct-collapsing');
    btn?.classList.remove('ct-charged');
    overlay.style.background = 'rgba(10, 12, 22, 0)';
    overlay.style.backdropFilter = 'blur(0px)';
    overlay.style.webkitBackdropFilter = 'blur(0px)';
    overlay.classList.remove('ct-active');
    sweep.classList.remove('ct-sweeping');

    // Navigate to tools
    window.history.pushState({}, '', '/tools');
    $$('.page-view').forEach(v => { v.classList.remove('active'); v.classList.add('hidden'); });
    const toolsView = $('#view-tools');
    toolsView.classList.remove('hidden');
    toolsView.classList.add('active');
    toolsView.classList.add('ct-reveal');
    window.scrollTo({ top: 0 });

    // Fade out blackout
    blackout.classList.remove('ct-black');

    // Stagger cards in
    setTimeout(() => {
      $$('.tool-page-card').forEach(card => card.classList.add('ct-card-in'));
    }, 120);

    // Cleanup
    setTimeout(() => {
      document.body.classList.remove('ct-transitioning');
      toolsView.classList.remove('ct-reveal');
    }, 800);

  }, 1480);
}

function initCinematic() {
  // Tools page: re-trigger card entry when navigated to normally (not via cinematic)
  const toolsView = $('#view-tools');
  if (!toolsView) return;

  // When navigating to /tools via nav link (not cinematic),
  // also trigger the card stagger so it never looks broken.
  const origNavigate = window._navigate || navigate;
  // Override navigate to add card entry for /tools
  window._ctOrigNavigate = navigate;
}

// ================================================================
// INIT
// ================================================================
document.addEventListener('DOMContentLoaded', () => {
  initModals();
  initNavigation();
  initUpload();
  initForm();
  initBenchmark();
  initFraudDetection();
  initCinematic();
  triggerReveal();

  // Ensure cards animate when /tools is loaded directly or via nav
  function maybeAnimateToolCards() {
    if (window.location.pathname === '/tools') {
      setTimeout(() => {
        $$('.tool-page-card').forEach(c => c.classList.add('ct-card-in'));
      }, 80);
    }
  }
  maybeAnimateToolCards();
  window.addEventListener('popstate', maybeAnimateToolCards);
});
