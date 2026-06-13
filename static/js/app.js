/* ============================================================
   Codebase Documentation Agent - frontend logic
   Pure vanilla JS. Canvas backdrop, scroll reveals, streaming
   NDJSON generation, live processing UI, results rendering.
   ============================================================ */

const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];
const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

/* ---------- Boot ---------- */
document.addEventListener('DOMContentLoaded', () => {
  document.body.classList.add('loaded');
  $$('.hero-title .w').forEach((w, i) => w.style.setProperty('--i', i));
  initBackground();
  initReveals();
  initMagnetic();
  initKeyStatus();
  initUpload();
});

/* ---------- Animated canvas backdrop (drifting particle field) ---------- */
function initBackground() {
  const canvas = $('#bg-canvas');
  if (!canvas || reduceMotion) return;
  const ctx = canvas.getContext('2d');
  let w, h, dpr, particles;

  function resize() {
    dpr = Math.min(window.devicePixelRatio || 1, 2);
    w = canvas.width = innerWidth * dpr;
    h = canvas.height = innerHeight * dpr;
    canvas.style.width = innerWidth + 'px';
    canvas.style.height = innerHeight + 'px';
    const count = Math.min(70, Math.floor((innerWidth * innerHeight) / 26000));
    particles = Array.from({ length: count }, () => ({
      x: Math.random() * w,
      y: Math.random() * h,
      vx: (Math.random() - 0.5) * 0.18 * dpr,
      vy: (Math.random() - 0.5) * 0.18 * dpr,
      r: (Math.random() * 1.4 + 0.5) * dpr,
    }));
  }
  resize();
  addEventListener('resize', resize);

  const LINK = 130 * dpr;
  function frame() {
    ctx.clearRect(0, 0, w, h);
    for (const p of particles) {
      p.x += p.vx; p.y += p.vy;
      if (p.x < 0 || p.x > w) p.vx *= -1;
      if (p.y < 0 || p.y > h) p.vy *= -1;
    }
    // links
    for (let i = 0; i < particles.length; i++) {
      for (let j = i + 1; j < particles.length; j++) {
        const a = particles[i], b = particles[j];
        const dx = a.x - b.x, dy = a.y - b.y;
        const dist = Math.hypot(dx, dy);
        if (dist < LINK) {
          ctx.strokeStyle = `rgba(45,212,191,${(1 - dist / LINK) * 0.16})`;
          ctx.lineWidth = dpr * 0.6;
          ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.lineTo(b.x, b.y); ctx.stroke();
        }
      }
    }
    // dots
    for (const p of particles) {
      ctx.fillStyle = 'rgba(127,233,218,0.5)';
      ctx.beginPath(); ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2); ctx.fill();
    }
    requestAnimationFrame(frame);
  }
  frame();
}

/* ---------- Scroll reveal ---------- */
function initReveals() {
  const els = $$('.reveal');
  if (reduceMotion || !('IntersectionObserver' in window)) {
    els.forEach((e) => e.classList.add('in'));
    return;
  }
  const io = new IntersectionObserver((entries) => {
    entries.forEach((e, i) => {
      if (e.isIntersecting) {
        e.target.style.transitionDelay = `${(i % 4) * 70}ms`;
        e.target.classList.add('in');
        io.unobserve(e.target);
      }
    });
  }, { threshold: 0.12, rootMargin: '0px 0px -8% 0px' });
  els.forEach((e) => io.observe(e));
}

/* ---------- Magnetic buttons ---------- */
function initMagnetic() {
  if (reduceMotion) return;
  $$('[data-magnetic]').forEach((btn) => {
    btn.addEventListener('pointermove', (e) => {
      const r = btn.getBoundingClientRect();
      const mx = e.clientX - r.left - r.width / 2;
      const my = e.clientY - r.top - r.height / 2;
      btn.style.transform = `translate(${mx * 0.12}px, ${my * 0.2}px)`;
    });
    btn.addEventListener('pointerleave', () => { btn.style.transform = ''; });
  });
}

/* ---------- API key status ---------- */
async function initKeyStatus() {
  const el = $('#key-status');
  try {
    const res = await fetch('/api/health');
    const data = await res.json();
    if (data.has_key) {
      el.classList.add('ok');
      $('.key-label', el).textContent = 'API key detected';
    } else {
      el.classList.add('bad');
      $('.key-label', el).textContent = 'API key not set';
    }
  } catch {
    el.classList.add('bad');
    $('.key-label', el).textContent = 'server offline';
  }
}

/* ---------- Upload + generation ---------- */
let selectedFile = null;

function initUpload() {
  const dz = $('#dropzone');
  const input = $('#file-input');
  const btnGen = $('#btn-generate');
  const btnSample = $('#btn-sample');

  const open = () => input.click();
  dz.addEventListener('click', (e) => { if (!e.target.closest('.dz-file')) open(); });
  dz.addEventListener('keydown', (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); open(); } });
  input.addEventListener('change', () => input.files[0] && setFile(input.files[0]));

  ['dragenter', 'dragover'].forEach((ev) =>
    dz.addEventListener(ev, (e) => { e.preventDefault(); dz.classList.add('dragover'); }));
  ['dragleave', 'drop'].forEach((ev) =>
    dz.addEventListener(ev, (e) => { e.preventDefault(); if (ev === 'dragleave' && dz.contains(e.relatedTarget)) return; dz.classList.remove('dragover'); }));
  dz.addEventListener('drop', (e) => {
    const f = e.dataTransfer.files[0];
    if (f) setFile(f);
  });

  $('#dz-file-clear').addEventListener('click', clearFile);
  btnGen.addEventListener('click', () => generate({ sample: false }));
  btnSample.addEventListener('click', () => {
    const nameEl = $('#project-name');
    if (!nameEl.value.trim() || nameEl.value.trim() === 'Project') nameEl.value = 'Expense Tracker';
    generate({ sample: true });
  });

  $('#btn-again').addEventListener('click', resetToUpload);
  $('#btn-download').addEventListener('click', downloadReadme);
  $('#btn-copy').addEventListener('click', copyReadme);
}

function setFile(file) {
  if (!file.name.toLowerCase().endsWith('.zip')) {
    showWarning('Please choose a .zip file.');
    return;
  }
  selectedFile = file;
  $('.dz-inner').hidden = true;
  $('#dz-file').hidden = false;
  $('#dz-file-name').textContent = file.name;
  $('#btn-generate').disabled = false;
  hideWarning();
  const stem = file.name.replace(/\.zip$/i, '').replace(/[_-]+/g, ' ').trim();
  if (stem) $('#project-name').value = stem.replace(/\b\w/g, (c) => c.toUpperCase());
}

function clearFile() {
  selectedFile = null;
  $('#file-input').value = '';
  $('.dz-inner').hidden = false;
  $('#dz-file').hidden = true;
  $('#btn-generate').disabled = true;
}

function showWarning(msg) { const w = $('#upload-warning'); w.textContent = msg; w.hidden = false; }
function hideWarning() { $('#upload-warning').hidden = true; }

/* ---------- Streaming generation ---------- */
let currentReadme = '';

async function generate({ sample }) {
  if (!sample && !selectedFile) { showWarning('Upload a .zip first, or use the sample project.'); return; }
  hideWarning();

  // switch to processing stage
  $('#stage-upload').hidden = true;
  $('#stage-results').hidden = true;
  const proc = $('#stage-processing');
  proc.hidden = false;
  proc.scrollIntoView({ behavior: reduceMotion ? 'auto' : 'smooth', block: 'center' });

  $('#proc-status').textContent = 'Reading the archive…';
  $('#proc-count').innerHTML = '&nbsp;';
  $('#proc-files').innerHTML = '';
  $('#progress-fill').style.width = '4%';

  const fd = new FormData();
  fd.append('project_name', $('#project-name').value || 'Project');
  if (sample) fd.append('sample', 'true');
  else fd.append('file', selectedFile);

  const fileEls = new Map();
  let total = 0;

  try {
    const res = await fetch('/api/generate', { method: 'POST', body: fd });
    if (!res.ok && !res.body) throw new Error(`Server error ${res.status}`);

    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buffer = '';

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      let nl;
      while ((nl = buffer.indexOf('\n')) >= 0) {
        const line = buffer.slice(0, nl).trim();
        buffer = buffer.slice(nl + 1);
        if (line) handleEvent(JSON.parse(line));
      }
    }

    function handleEvent(ev) {
      if (ev.type === 'walk') {
        total = ev.total;
        $('#proc-status').textContent = 'Summarizing files';
        $('#proc-count').textContent = `0 / ${total} files`;
        const list = $('#proc-files');
        ev.paths.forEach((p) => {
          const li = document.createElement('li');
          li.className = 'proc-file';
          li.innerHTML = `<span class="pf-dot"></span><span class="pf-path">${escapeHtml(p)}</span>
            <span class="pf-check"><svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="M20 6 9 17l-5-5"/></svg></span>`;
          list.appendChild(li);
          fileEls.set(p, li);
        });
        const first = fileEls.get(ev.paths[0]);
        if (first) first.classList.add('active');
      } else if (ev.type === 'progress') {
        const el = fileEls.get(ev.file.path);
        if (el) { el.classList.remove('active'); el.classList.add('done'); }
        const next = [...fileEls.values()][ev.index + 1];
        if (next) next.classList.add('active');
        const pct = Math.round(((ev.index + 1) / total) * 92) + 4;
        $('#progress-fill').style.width = pct + '%';
        $('#proc-count').textContent = `${ev.index + 1} / ${total} files`;
        addSummaryCard(ev.file); // stream summary cards into the results section live
      } else if (ev.type === 'status') {
        $('#proc-status').textContent = ev.message + '…';
        $('#progress-fill').style.width = '97%';
      } else if (ev.type === 'done') {
        $('#progress-fill').style.width = '100%';
        setTimeout(() => renderResults(ev), 350);
      } else if (ev.type === 'error') {
        failProcessing(ev.message);
      }
    }
  } catch (err) {
    failProcessing(err.message || 'Something went wrong.');
  }
}

function failProcessing(message) {
  $('#stage-processing').hidden = true;
  $('#stage-upload').hidden = false;
  showWarning(message);
  $('#stage-upload').scrollIntoView({ behavior: reduceMotion ? 'auto' : 'smooth', block: 'center' });
}

/* ---------- Results ---------- */
function renderResults(data) {
  currentReadme = data.readme || '';
  $('#stage-processing').hidden = true;
  const results = $('#stage-results');
  results.hidden = false;

  // stat counters
  const stats = data.stats || {};
  const vals = [stats.files || 0, stats.lines || 0, stats.chunked || 0, stats.summaries || 0];
  $$('.stat-val').forEach((el, i) => countUp(el, vals[i]));

  // README
  $('#readme').innerHTML = renderMarkdown(currentReadme);

  results.scrollIntoView({ behavior: reduceMotion ? 'auto' : 'smooth', block: 'start' });
}

/* summaries arrive live during progress; collect + render incrementally */
function addSummaryCard(file) {
  const wrap = $('#summaries');
  const card = document.createElement('div');
  card.className = 'summary';
  const chunkPill = file.chunks > 1 ? `<span class="pill accent">${file.chunks} chunks</span>` : '';
  card.innerHTML = `
    <button class="summary-btn" type="button">
      <span class="s-path">${escapeHtml(file.path)}</span>
      <span class="s-lang">${escapeHtml(file.language)}</span>
      <span class="s-chev"><svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m9 6 6 6-6 6"/></svg></span>
    </button>
    <div class="summary-body"><div class="summary-inner">
      <div class="pills"><span class="pill">${escapeHtml(file.language)}</span><span class="pill">${file.lines} lines</span>${chunkPill}</div>
      ${renderMarkdown(file.summary)}
    </div></div>`;
  card.querySelector('.summary-btn').addEventListener('click', () => card.classList.toggle('open'));
  wrap.appendChild(card);
}

function countUp(el, target) {
  if (reduceMotion || target === 0) { el.textContent = target.toLocaleString(); return; }
  const dur = 900, start = performance.now();
  function tick(now) {
    const t = Math.min((now - start) / dur, 1);
    const eased = 1 - Math.pow(1 - t, 3);
    el.textContent = Math.round(target * eased).toLocaleString();
    if (t < 1) requestAnimationFrame(tick);
  }
  requestAnimationFrame(tick);
}

/* ---------- README actions ---------- */
function downloadReadme() {
  const blob = new Blob([currentReadme], { type: 'text/markdown' });
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = 'README.md';
  a.click();
  URL.revokeObjectURL(a.href);
}
async function copyReadme() {
  try {
    await navigator.clipboard.writeText(currentReadme);
    const b = $('#btn-copy'); const old = b.textContent;
    b.textContent = 'Copied'; setTimeout(() => (b.textContent = old), 1400);
  } catch { /* ignore */ }
}

function resetToUpload() {
  $('#stage-results').hidden = true;
  $('#stage-processing').hidden = true;
  $('#stage-upload').hidden = false;
  $('#summaries').innerHTML = '';
  clearFile();
  $('#stage-upload').scrollIntoView({ behavior: reduceMotion ? 'auto' : 'smooth', block: 'center' });
}

/* ---------- Tiny markdown renderer ---------- */
function escapeHtml(s) {
  return String(s).replace(/[&<>"']/g, (c) =>
    ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}

function renderMarkdown(md) {
  if (!md) return '';
  const blocks = [];
  // pull fenced code blocks out first
  md = md.replace(/```(\w*)\n([\s\S]*?)```/g, (_, lang, code) => {
    blocks.push(`<pre><code>${escapeHtml(code.replace(/\n$/, ''))}</code></pre>`);
    return ` ${blocks.length - 1} `;
  });

  const inline = (t) => escapeHtml(t)
    .replace(/`([^`]+)`/g, '<code>$1</code>')
    .replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>')
    .replace(/(^|[^*])\*([^*]+)\*/g, '$1<em>$2</em>')
    .replace(/\[([^\]]+)\]\(([^)]+)\)/g, '<a href="$2" target="_blank" rel="noopener">$1</a>');

  const lines = md.split('\n');
  let html = '', list = null;

  const closeList = () => { if (list) { html += `</${list}>`; list = null; } };

  for (let raw of lines) {
    const ph = raw.match(/^ (\d+) $/);
    if (ph) { closeList(); html += blocks[+ph[1]]; continue; }

    const line = raw.trimEnd();
    if (!line.trim()) { closeList(); continue; }

    let m;
    if ((m = line.match(/^(#{1,4})\s+(.*)$/))) {
      closeList();
      const lvl = m[1].length;
      html += `<h${lvl}>${inline(m[2])}</h${lvl}>`;
    } else if ((m = line.match(/^\s*[-*]\s+(.*)$/))) {
      if (list !== 'ul') { closeList(); list = 'ul'; html += '<ul>'; }
      html += `<li>${inline(m[1])}</li>`;
    } else if ((m = line.match(/^\s*\d+\.\s+(.*)$/))) {
      if (list !== 'ol') { closeList(); list = 'ol'; html += '<ol>'; }
      html += `<li>${inline(m[1])}</li>`;
    } else {
      closeList();
      html += `<p>${inline(line)}</p>`;
    }
  }
  closeList();
  return html;
}
