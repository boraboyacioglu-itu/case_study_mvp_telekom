// ── Constants ──────────────────────────────────────────────────────────────
const CHART_COLORS = [
  'rgba(99,102,241,.75)',
  'rgba(139,92,246,.75)',
  'rgba(16,185,129,.75)',
  'rgba(245,158,11,.75)',
  'rgba(239,68,68,.75)',
  'rgba(59,130,246,.75)',
  'rgba(236,72,153,.75)',
  'rgba(20,184,166,.75)',
];

const LOADING_STEPS = [
  'Reading file…',
  'Cleaning data…',
  'Finding patterns…',
  'Generating insights…',
];

const chartInstances = {};
let stepTimer = null;
let currentSummary = '';
let currentFile = null;

// ── Helpers ────────────────────────────────────────────────────────────────
function escAttr(s) {
  return String(s).replace(/&/g,'&amp;').replace(/"/g,'&quot;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
}

// ── Dropzone ───────────────────────────────────────────────────────────────
const dz = document.getElementById('dropzone');
const fi = document.getElementById('file-input');

dz.addEventListener('click', () => fi.click());
dz.addEventListener('dragover', e => { e.preventDefault(); dz.classList.add('over'); });
dz.addEventListener('dragleave', () => dz.classList.remove('over'));
dz.addEventListener('drop', e => {
  e.preventDefault();
  dz.classList.remove('over');
  if (e.dataTransfer.files[0]) upload(e.dataTransfer.files[0]);
});
fi.addEventListener('change', () => { if (fi.files[0]) upload(fi.files[0]); });

// ── Section switching ──────────────────────────────────────────────────────
function show(name) {
  document.getElementById('section-upload').style.display  = name === 'upload'  ? 'flex'         : 'none';
  document.getElementById('section-loading').style.display = name === 'loading' ? 'flex'         : 'none';
  document.getElementById('section-results').style.display = name === 'results' ? 'block'        : 'none';
  document.getElementById('new-btn').style.display         = name !== 'upload'  ? 'inline-block' : 'none';
}

// ── Loading animation ──────────────────────────────────────────────────────
function startLoading() {
  let i = 0;
  const lbl = document.getElementById('loading-label');
  lbl.textContent = LOADING_STEPS[0];
  stepTimer = setInterval(() => {
    i = Math.min(i + 1, LOADING_STEPS.length - 1);
    lbl.textContent = LOADING_STEPS[i];
  }, 2400);
}

function stopLoading() { clearInterval(stepTimer); }

// ── Upload & analyse ───────────────────────────────────────────────────────
async function upload(file, config) {
  currentFile = file;
  show('loading');
  startLoading();

  const form = new FormData();
  form.append('file', file);
  if (config) {
    form.append('n_num',      config.n_num);
    form.append('n_cat',      config.n_cat);
    form.append('thr_num',    config.thr_num);
    form.append('thr_cat',    config.thr_cat);
    form.append('n_findings', config.n_findings);
  }

  try {
    const res  = await fetch('/api/analyse', { method: 'POST', body: form });
    const data = await res.json();
    stopLoading();

    if (!res.ok) { showError(data.detail || 'Something went wrong.'); return; }

    render(data, file.name);
    show('results');
  } catch {
    stopLoading();
    showError('Network error — please try again.');
  }
}

// ── Config panel ───────────────────────────────────────────────────────────
function toggleConfig() {
  const panel = document.getElementById('config-panel');
  const arrow = document.getElementById('config-arrow');
  const open = panel.style.display === 'block';
  panel.style.display = open ? 'none' : 'block';
  arrow.classList.toggle('open', !open);
}

function regenerate() {
  if (!currentFile) return;
  const btn = document.querySelector('.config-regen-btn');
  btn.disabled = true;
  const config = {
    n_num:      parseInt(document.getElementById('cfg-n-num').value,      10),
    n_cat:      parseInt(document.getElementById('cfg-n-cat').value,      10),
    thr_num:    parseFloat(document.getElementById('cfg-thr-num').value),
    thr_cat:    parseFloat(document.getElementById('cfg-thr-cat').value),
    n_findings: parseInt(document.getElementById('cfg-n-findings').value, 10),
  };
  upload(currentFile, config).finally(() => { btn.disabled = false; });
}

function showError(msg) {
  show('upload');
  document.querySelector('.error-card')?.remove();
  const el = document.createElement('div');
  el.className = 'error-card';
  el.innerHTML = `<span>⚠️</span><div>${msg}</div>`;
  document.querySelector('.upload-card').prepend(el);
}

function resetApp() {
  fi.value = '';
  currentFile = null;
  document.querySelector('.error-card')?.remove();
  document.getElementById('config-panel').style.display = 'none';
  document.getElementById('config-arrow').classList.remove('open');
  show('upload');
}

// ── Modal ──────────────────────────────────────────────────────────────────
const modalOverlay = document.getElementById('modal-overlay');

document.getElementById('insights-grid').addEventListener('click', e => {
  const card = e.target.closest('.insight-card');
  if (card) openModal('insight', card.dataset.insight, card.dataset.label);
});

document.getElementById('charts-grid').addEventListener('click', e => {
  const btn = e.target.closest('.explain-btn');
  if (btn) openModal('chart', btn.dataset.title, btn.dataset.title);
});

modalOverlay.addEventListener('click', e => {
  if (e.target === modalOverlay) closeModal();
});

document.addEventListener('keydown', e => {
  if (e.key === 'Escape') closeModal();
});

async function openModal(type, content, label) {
  document.getElementById('modal-title').textContent = label;
  document.getElementById('modal-text').textContent = '';
  document.getElementById('modal-loading').style.display = 'block';
  modalOverlay.style.display = 'flex';

  try {
    const res = await fetch('/api/explain', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ type, content, context: currentSummary }),
    });
    const data = await res.json();
    document.getElementById('modal-loading').style.display = 'none';
    document.getElementById('modal-text').textContent = res.ok
      ? data.explanation
      : (data.detail || 'Failed to load explanation.');
  } catch {
    document.getElementById('modal-loading').style.display = 'none';
    document.getElementById('modal-text').textContent = 'Network error.';
  }
}

function closeModal() {
  modalOverlay.style.display = 'none';
}

// ── Render results ─────────────────────────────────────────────────────────
function render(data, filename) {
  currentSummary = data.summary || '';
  const removedRows = data.stats.original_rows - data.stats.rows;
  const removedCols = data.stats.original_cols - data.stats.cols;

  document.getElementById('file-info').innerHTML = `
    <div class="file-pill fade-in">
      <div class="file-dot"></div>
      <span>${filename} &nbsp;·&nbsp; ${data.stats.rows.toLocaleString()} rows &nbsp;×&nbsp; ${data.stats.cols} columns</span>
    </div>`;

  document.getElementById('stats-row').innerHTML = [
    ['Rows',     data.stats.rows.toLocaleString(), removedRows > 0 ? `${removedRows} removed` : ''],
    ['Columns',  data.stats.cols,                  removedCols > 0 ? `${removedCols} dropped` : ''],
    ['Charts',   data.charts.length,               ''],
    ['Insights', data.insights.length,             ''],
  ].map(([lbl, val, note]) => `
    <div class="stat-card fade-in">
      <div class="stat-label">${lbl}</div>
      <div class="stat-value">${val}</div>
      ${note ? `<div class="stat-note">${note}</div>` : ''}
    </div>`).join('');

  document.getElementById('insights-grid').innerHTML = data.insights.map((txt, i) => `
    <div class="insight-card fade-in" style="animation-delay:${i * 60}ms"
         data-insight="${escAttr(txt)}" data-label="Insight ${i + 1}">
      <div class="insight-num">${i + 1}</div>
      <div class="insight-text">${txt}</div>
    </div>`).join('');


  const grid = document.getElementById('charts-grid');
  grid.innerHTML = '';

  data.charts.forEach((ch, idx) => {
    const id = `chart-${idx}`;
    const badgeClass = {
      scatter: 'badge-scatter', bar: 'badge-bar',
      histogram: 'badge-histogram', line: 'badge-line',
    }[ch.chart] || 'badge-bar';

    const card = document.createElement('div');
    card.className = 'chart-card fade-in';
    card.style.animationDelay = `${idx * 70}ms`;
    card.innerHTML = `
      <div class="chart-header">
        <div class="chart-title">${formatTitle(ch.title, data.col_names)}</div>
        <span class="chart-badge ${badgeClass}">${ch.chart}</span>
      </div>
      <div class="chart-wrap"><canvas id="${id}"></canvas></div>
      <button class="explain-btn" data-title="${escAttr(ch.title)}">Explain</button>`;
    grid.appendChild(card);
    requestAnimationFrame(() => drawChart(id, ch));
  });
}

// ── Column name formatting ─────────────────────────────────────────────────
function formatTitle(title, colNames) {
  // Longest names first to avoid partial-match clobbering shorter ones
  const entries = Object.entries(colNames).sort((a, b) => b[0].length - a[0].length);
  for (const [orig, friendly] of entries) {
    if (!title.includes(orig)) continue;
    const span = `<span class="col-name" data-orig="${orig}">${friendly}</span>`;
    title = title.split(orig).join(span);
  }
  return title;
}

// ── Chart rendering ────────────────────────────────────────────────────────
const baseOpts = {
  responsive: true,
  maintainAspectRatio: false,
  animation: { duration: 550, easing: 'easeOutQuart' },
  plugins: {
    legend: { display: false },
    tooltip: {
      backgroundColor: 'rgba(15,23,42,.92)',
      titleFont: { family: 'Inter', size: 12 },
      bodyFont:  { family: 'Inter', size: 12 },
      padding: 10,
      cornerRadius: 8,
    },
  },
  scales: {
    x: {
      grid: { color: 'rgba(226,232,240,.7)' },
      ticks: { font: { family: 'Inter', size: 11 }, color: '#94a3b8', maxRotation: 45, maxTicksLimit: 12 },
    },
    y: {
      grid: { color: 'rgba(226,232,240,.7)' },
      ticks: { font: { family: 'Inter', size: 11 }, color: '#94a3b8' },
    },
  },
};

function drawChart(id, ch) {
  const ctx = document.getElementById(id)?.getContext('2d');
  if (!ctx) return;
  chartInstances[id]?.destroy();

  let cfg;

  if (ch.chart === 'scatter') {
    cfg = {
      type: 'scatter',
      data: {
        datasets: [{
          data: ch.data,
          backgroundColor: 'rgba(99,102,241,.35)',
          pointRadius: 3,
          pointHoverRadius: 5,
          pointBorderWidth: 0,
        }],
      },
      options: {
        ...baseOpts,
        scales: {
          x: { ...baseOpts.scales.x, title: { display: true, text: ch.x, color: '#64748b', font: { size: 11, family: 'Inter' } } },
          y: { ...baseOpts.scales.y, title: { display: true, text: ch.y, color: '#64748b', font: { size: 11, family: 'Inter' } } },
        },
      },
    };

  } else if (ch.chart === 'bar') {
    cfg = {
      type: 'bar',
      data: {
        labels: ch.data.map(d => d.label),
        datasets: [{
          data: ch.data.map(d => d.value),
          backgroundColor: ch.data.map((_, i) => CHART_COLORS[i % CHART_COLORS.length]),
          borderRadius: 6,
          borderSkipped: false,
        }],
      },
      options: { ...baseOpts },
    };

  } else if (ch.chart === 'histogram') {
    const labels = ch.data.map(d => {
      const m = d.bin.match(/-?[\d.]+/g);
      return m ? parseFloat(m[0]).toLocaleString(undefined, { maximumFractionDigits: 1 }) : d.bin;
    });
    cfg = {
      type: 'bar',
      data: {
        labels,
        datasets: [{
          data: ch.data.map(d => d.count),
          backgroundColor: 'rgba(99,102,241,.72)',
          borderRadius: 4,
          borderSkipped: false,
          barPercentage: 1.0,
          categoryPercentage: 0.94,
        }],
      },
      options: { ...baseOpts },
    };

  } else if (ch.chart === 'line') {
    cfg = {
      type: 'line',
      data: {
        labels: ch.data.map(d => d.x),
        datasets: [{
          data: ch.data.map(d => d.y),
          borderColor: 'rgba(99,102,241,1)',
          backgroundColor: 'rgba(99,102,241,.08)',
          fill: true,
          tension: 0.42,
          pointRadius: 0,
          pointHoverRadius: 4,
          borderWidth: 2,
        }],
      },
      options: { ...baseOpts },
    };
  }

  if (cfg) chartInstances[id] = new Chart(ctx, cfg);
}
