const API = 'api.php';
const REVIEWER_KEY = 'stt-annotator.reviewer';

const state = {
  segments: [],
  byId: new Map(),
  current: null,
  annotation: null,
  dirty: false,
  filters: { source: '', status: '', text: '' },
};

const $ = (id) => document.getElementById(id);

async function api(action, params = {}, options = {}) {
  const url = new URL(API, window.location.href);
  url.searchParams.set('action', action);
  for (const [k, v] of Object.entries(params)) {
    if (v !== undefined && v !== null && v !== '') url.searchParams.set(k, v);
  }
  const attempts = options.method && options.method !== 'GET' ? 1 : 3;
  let lastError;
  for (let attempt = 0; attempt < attempts; attempt++) {
    try {
      const res = await fetch(url, options);
      if (!res.ok) {
        let message = `${res.status}`;
        try {
          const body = await res.json();
          message = body.error || message;
        } catch (_) { /* keep status */ }
        throw new Error(message);
      }
      return await res.json();
    } catch (err) {
      lastError = err;
      if (attempt + 1 < attempts) await new Promise((r) => setTimeout(r, 500 * (attempt + 1)));
    }
  }
  throw lastError;
}

function reviewer() {
  return localStorage.getItem(REVIEWER_KEY) || '';
}

function setReviewer(name) {
  localStorage.setItem(REVIEWER_KEY, name.trim());
}

function draftKey(segmentId) {
  return `stt-annotator.draft.${segmentId}.${reviewer() || 'anon'}`;
}

function statusClass(segment) {
  const progress = segment.progress || {};
  for (const s of ['ok', 'reject', 'needs_second_listener', 'in_progress']) {
    if (progress[s] > 0) return s;
  }
  return '';
}

function statusLabel(segment) {
  const cls = statusClass(segment);
  return cls || 'не размечено';
}

function renderList() {
  const list = $('segment-list');
  list.innerHTML = '';
  const { source, status, text } = state.filters;
  let shown = 0;
  for (const segment of state.segments) {
    if (source && segment.source_id !== source) continue;
    const cls = statusClass(segment);
    if (status === 'unannotated' && cls) continue;
    if (status && status !== 'unannotated' && cls !== status) continue;
    if (text) {
      const hay = `${segment.id} ${segment.source_title} ${segment.speaker || ''}`.toLowerCase();
      if (!hay.includes(text.toLowerCase())) continue;
    }
    shown++;
    const li = document.createElement('li');
    li.dataset.id = segment.id;
    if (state.current?.id === segment.id) li.classList.add('active');
    const iaa = segment.iaa ? '<span class="badge iaa">IAA</span>' : '';
    const badge = cls ? `<span class="badge ${cls}">${cls}</span>` : '';
    li.innerHTML = `
      <span class="id">${escapeHtml(segment.id)}</span>
      <span class="sub">
        <span>${formatDuration(segment.duration_s)}</span>
        <span>${escapeHtml(segment.timecode)}</span>
        ${iaa}${badge}
      </span>`;
    li.addEventListener('click', () => selectSegment(segment.id));
    list.appendChild(li);
  }
  if (!shown) {
    const li = document.createElement('li');
    li.textContent = 'Нет отрезков под фильтром';
    li.className = 'sub';
    list.appendChild(li);
  }
  const done = state.segments.filter((s) => ['ok', 'reject', 'needs_second_listener'].includes(statusClass(s))).length;
  $('progress').textContent = `${done} / ${state.segments.length} размечено`;
}

function formatDuration(seconds) {
  const s = Math.round(seconds || 0);
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;
}

function escapeHtml(value) {
  return String(value ?? '').replace(/[&<>"']/g, (c) => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
  }[c]));
}

function wordCount(text) {
  return (text.match(/[0-9A-Za-zА-Яа-яЁё]+/g) || []).length;
}

function setSaveState(text, cls = '') {
  const el = $('save-state');
  if (!el) return;
  el.textContent = text;
  el.className = `save-state ${cls}`;
}

async function selectSegment(id) {
  if (state.dirty && !confirm('Есть несохранённые правки. Перейти к другому отрезку?')) return;
  const res = await api('get', { id, reviewer: reviewer() });
  state.current = res.segment;
  state.annotation = res.annotation;
  state.dirty = false;
  renderList();
  renderEditor(res);
}

function renderEditor(res) {
  const editor = $('editor');
  const tpl = $('editor-template');
  editor.innerHTML = '';
  editor.appendChild(tpl.content.cloneNode(true));

  const segment = res.segment;
  $('seg-title').textContent = `${segment.id} · ${segment.source_title}`;
  $('seg-meta').textContent = `${segment.timecode} · ${formatDuration(segment.duration_s)} · предв. спикер: ${segment.speaker || '—'}${segment.iaa ? ' · IAA (второй разметчик)' : ''}`;

  const player = $('player');
  player.src = `data/segments/${encodeURIComponent(segment.id)}/audio.wav`;

  $('source-link').href = segment.deep_link;

  $('draft').textContent = res.draft || '';
  $('draft-box').open = !res.annotation;

  const saved = res.annotation;
  const backup = localStorage.getItem(draftKey(segment.id));
  const ref = $('ref');
  ref.value = saved?.ref_text ?? backup ?? res.draft ?? '';
  $('speaker').value = saved?.speaker || segment.speaker || '';
  $('status').value = saved?.status || 'in_progress';
  $('notes').value = saved?.notes || '';

  const updateCount = () => { $('word-count').textContent = `${wordCount(ref.value)} слов`; };
  updateCount();
  ref.addEventListener('input', () => {
    state.dirty = true;
    setSaveState('не сохранено');
    localStorage.setItem(draftKey(segment.id), ref.value);
    updateCount();
  });

  $('restore-draft').addEventListener('click', () => {
    if (confirm('Заменить текст черновиком ASR?')) {
      ref.value = res.draft || '';
      ref.dispatchEvent(new Event('input'));
    }
  });

  const chips = (container, values) => {
    const box = $(container);
    box.innerHTML = '';
    for (const value of values || []) {
      const span = document.createElement('span');
      span.className = 'chip';
      span.textContent = value;
      box.appendChild(span);
    }
    if (!values || !values.length) box.innerHTML = '<span class="chip">—</span>';
  };
  chips('terms', segment.terms);
  chips('numbers', segment.numbers);

  $('history').textContent = (res.history || [])
    .slice(-3)
    .map((h) => `${h.reviewer} ${h.status} ${h.ts ? new Date(h.ts).toLocaleString('ru-RU') : ''}`)
    .join(' · ');

  $('save').addEventListener('click', save);
  $('prev').addEventListener('click', () => move(-1));
  $('next').addEventListener('click', () => move(1));
  setSaveState(saved ? 'сохранено' : '', saved ? 'saved' : '');
}

function visibleSegments() {
  return [...document.querySelectorAll('#segment-list li[data-id]')].map((li) => li.dataset.id);
}

function move(delta) {
  if (!state.current) return;
  const ids = visibleSegments();
  const pos = ids.indexOf(state.current.id);
  const next = ids[pos + delta];
  if (next) selectSegment(next);
}

async function save() {
  if (!state.current) return;
  const name = reviewer();
  if (!name) {
    alert('Укажите имя разметчика вверху страницы.');
    $('reviewer').focus();
    return;
  }
  $('save').disabled = true;
  try {
    await api('save', {}, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        id: state.current.id,
        reviewer: name,
        ref_text: $('ref').value,
        speaker: $('speaker').value,
        status: $('status').value,
        notes: $('notes').value,
      }),
    });
    state.dirty = false;
    localStorage.removeItem(draftKey(state.current.id));
    const segment = state.byId.get(state.current.id);
    if (segment) {
      segment.progress = segment.progress || { annotated_by: [] };
      if (!segment.progress.annotated_by.includes(name)) segment.progress.annotated_by.push(name);
      const status = $('status').value;
      segment.progress[status] = (segment.progress[status] || 0) + 1;
    }
    setSaveState('сохранено', 'saved');
    renderList();
  } catch (err) {
    setSaveState('ошибка', 'error');
    alert(`Не удалось сохранить: ${err.message}`);
  } finally {
    $('save').disabled = false;
  }
}

function bindGlobal() {
  $('reviewer').value = reviewer();
  $('reviewer').addEventListener('change', (e) => setReviewer(e.target.value));

  const helpDialog = $('help-dialog');
  $('help').addEventListener('click', () => helpDialog.showModal());
  $('help-close').addEventListener('click', () => {
    helpDialog.close();
    localStorage.setItem('stt-annotator.help-seen', '1');
  });
  if (!localStorage.getItem('stt-annotator.help-seen')) {
    helpDialog.showModal();
    localStorage.setItem('stt-annotator.help-seen', '1');
  }
  $('filter-source').addEventListener('change', (e) => { state.filters.source = e.target.value; renderList(); });
  $('filter-status').addEventListener('change', (e) => { state.filters.status = e.target.value; renderList(); });
  $('filter-text').addEventListener('input', (e) => { state.filters.text = e.target.value; renderList(); });

  document.addEventListener('keydown', (e) => {
    if ((e.ctrlKey || e.metaKey) && (e.key === 'Enter' || e.key.toLowerCase() === 's')) {
      if (state.current) { e.preventDefault(); save(); }
    }
    if (e.altKey && e.key === 'ArrowLeft') { e.preventDefault(); move(-1); }
    if (e.altKey && e.key === 'ArrowRight') { e.preventDefault(); move(1); }
  });
  window.addEventListener('beforeunload', (e) => {
    if (state.dirty) { e.preventDefault(); e.returnValue = ''; }
  });
}

async function init() {
  bindGlobal();
  const res = await api('index');
  state.segments = res.segments;
  state.byId = new Map(res.segments.map((s) => [s.id, s]));
  const sourceSelect = $('filter-source');
  const seen = new Map();
  for (const segment of res.segments) seen.set(segment.source_id, segment.source_title);
  for (const [id, title] of seen) {
    const option = document.createElement('option');
    option.value = id;
    option.textContent = title.length > 60 ? `${title.slice(0, 60)}…` : title;
    sourceSelect.appendChild(option);
  }
  renderList();
  if (res.segments.length) selectSegment(res.segments[0].id);
}

init().catch((err) => {
  $('editor').innerHTML = `<p class="hint">Не удалось загрузить набор: ${escapeHtml(err.message)}</p>`;
});
