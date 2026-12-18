(() => {
  'use strict';
  const $ = id => document.getElementById(id);
  const nonce = document.querySelector('meta[name="nonce"]').content;
  const names = {main: ['메인 카메라', 'Main camera'], top: ['위쪽 카메라', 'Top camera'], front: ['정면 카메라', 'Front camera']};
  const phases = {
    ready: ['실행 준비', 'Ready to start'], starting: ['에이전트 시작 중', 'Starting agent'],
    running: ['실행 중', 'Running'], done: ['실행 완료', 'Run complete'],
    failed: ['실행 실패', 'Run failed'], stopped: ['정지됨 · 초기화 필요', 'Stopped · clear to release']
  };
  let lang = 'ko', state = null, online = false, busy = false, currentPanel = 'run';
  let previewPending = false, previewTimer = null, previewVersion = 0, previewQueue = Promise.resolve(), lastImage = '', pollActive = false, initialized = false, lastEvents = null;
  const t = (ko, en) => lang === 'ko' ? ko : en;
  const tr = pair => t(...pair);
  const selectedTask = () => state?.catalog?.find(task => task.id === $('task').value);
  const defaultPrompt = () => tr(selectedTask()?.prompt || ['', '']);
  function taskLabel(task) {
    const title = task.id === 'missing' ? t('강사 도전 과제', 'Instructor challenge') : tr(task.title);
    return task.level ? t(`${task.level}단계 · ${title}`, `Level ${task.level} · ${title}`) : title;
  }
  function loadTasks(id) {
    const select = $('task');
    select.replaceChildren();
    for (const core of [true, false]) {
      const group = document.createElement('optgroup');
      group.label = core ? t('단계별 과제', 'Graded tasks') : t('추가 연습', 'Extra practice');
      for (const task of state?.catalog || []) {
        if ((task.level > 0) === core) group.append(new Option(taskLabel(task), task.id));
      }
      if (group.children.length) select.append(group);
    }
    select.value = id;
    showCriteria();
  }
  function showCriteria() {
    const task = selectedTask();
    const text = task?.id === 'missing'
      ? t('실행 후 기록에서 판정 근거를 확인하세요.', 'See the assessment in Events after the run.')
      : task ? tr(task.criteria) : '';
    $('criteria').hidden = !text;
    $('criteria').textContent = text ? t('성공 기준 · ', 'Success criteria · ') + text : '';
  }
  function translate() {
    document.documentElement.lang = lang;
    document.querySelectorAll('[data-i18n]').forEach(el => { el.textContent = tr(el.dataset.i18n.split('|')); });
    document.querySelectorAll('[data-i18n-label]').forEach(el => { el.setAttribute('aria-label', tr(el.dataset.i18nLabel.split('|'))); });
    $('language').value = lang;
    render();
  }
  function panel(name) {
    currentPanel = name;
    $('panel').hidden = !name;
    for (const id of ['run', 'events', 'settings']) {
      $(id + '-panel').hidden = id !== name;
      const button = document.querySelector(`[data-panel="${id}"]`);
      button.classList.toggle('selected', id === name);
      button.setAttribute('aria-expanded', String(id === name));
    }
    const titles = {run: ['새 실행', 'New run'], events: ['실행 기록', 'Run details'], settings: ['언어', 'Language']};
    if (name) $('panel-title').textContent = tr(titles[name]);
  }
  function notify(message) { $('toast-text').textContent = message; $('toast').hidden = !message; }
  function seedValue() {
    const value = $('seed').value.trim();
    if (!value) return null;
    const n = Number(value);
    if (!Number.isInteger(n) || n < 0 || n > 2147483647) throw new Error(t('시드는 0부터 2147483647까지의 정수여야 합니다.', 'Seed must be an integer from 0 to 2147483647.'));
    return n;
  }
  async function request(path, data) {
    const response = await fetch(path, {method: data === undefined ? 'GET' : 'POST', headers: {'X-Lab-Nonce': nonce, ...(data === undefined ? {} : {'Content-Type': 'application/json'})}, ...(data === undefined ? {} : {body: JSON.stringify(data)}), cache: 'no-store'});
    if (!response.ok) {
      let message = `${response.status} ${response.statusText}`;
      try { const body = await response.json(); message = body.error || body.detail || message; } catch (_) {}
      throw new Error(String(message));
    }
    return response.json();
  }
  async function action(path, data) {
    busy = true; render();
    try {
      const response = await request(path, data);
      if (path === '/api/reset?reuse_seed=true') $('seed').value = response.fixed_seed;
      await poll();
      if (path === '/api/start') panel('events');
    }
    catch (error) { notify(error.message); await poll(); }
    finally { busy = false; render(); }
  }
  function render() {
    const phase = state?.phase;
    const available = state?.agents || {};
    for (const option of $('agent').options) {
      option.disabled = available[option.value] !== true;
      const name = option.value === 'codex' ? 'Codex' : 'Claude';
      option.textContent = option.disabled ? `${name} ${t('(CLI와 키 확인)', '(check CLI and key)')}` : name;
    }
    if (state && phase !== 'ready') $('agent').value = state.agent;
    const agentAvailable = available[$('agent').value] === true;
    $('connection').textContent = online ? t('연결됨', 'Connected') : t('연결 확인 중', 'Connecting');
    $('link-dot').classList.toggle('good', online);
    $('gate-text').textContent = !online ? t('서버 연결 확인 중', 'Checking server connection') : tr(phases[phase] || ['상태 확인 중', 'Checking state']);
    $('gate').classList.toggle('driving', online && phase === 'running');
    $('gate').classList.toggle('stop', phase === 'stopped' || phase === 'failed');
    $('gate-dot').classList.toggle('good', online && (phase === 'ready' || phase === 'running' || phase === 'done'));
    $('stop').classList.toggle('latched', phase === 'stopped');
    $('stop-banner').hidden = phase !== 'stopped';
    $('start').disabled = !selectedTask() || !$('prompt').value.trim() || !online || busy || previewPending || phase !== 'ready' || !agentAvailable;
    $('reset').disabled = !online || busy || phase === 'starting' || phase === 'running';
    $('stop').disabled = !online;
    $('task').disabled = !online || busy || phase !== 'ready';
    $('agent').disabled = !online || busy || phase !== 'ready' || !Object.values(available).some(value => value === true);
    $('seed').disabled = !online || busy || phase !== 'ready';
    $('prompt').disabled = busy || phase !== 'ready';
    $('repeat').hidden = !['done','failed','stopped'].includes(phase);
    $('repeat').disabled = $('reset').disabled;
    $('run-hint').textContent = phase === 'stopped' ? t('초기화하면 정지 잠금과 이전 결과가 지워집니다.', 'Clear releases the stop and removes the previous result.') : phase !== 'ready' ? t('다시 실행하려면 초기화하세요.', 'Clear before starting another run.') : !agentAvailable ? t('사용 가능한 에이전트를 선택하세요.', 'Select an available agent.') : '';
    $('camera-name').textContent = tr(names[$('view').value]);
    const age = state?.age;
    const stale = !online || typeof age !== 'number';
    $('freshness').textContent = typeof age === 'number' && online ? t(`영상 ${age.toFixed(1)}초 전`, `Image ${age.toFixed(1)}s ago`) + (stale ? t(' · 오래됨', ' · stale') : '') : t('영상 시간 —', 'Image age —');
    $('freshness').classList.toggle('stale-label', stale);
    $('camera').style.opacity = stale ? '.55' : '1';
    const visible = Boolean(state?.has_image) && !previewPending;
    $('camera').hidden = !visible;
    $('camera-empty').hidden = visible;
    if (visible) {
      const key = `${$('view').value}:${state.revision}`;
      if (key !== lastImage) { lastImage = key; $('camera').src = `/api/image/${$('view').value}?v=${encodeURIComponent(state.revision)}`; }
    }
    const valid = online && !stale;
    const format = value => typeof value === 'number' && Number.isFinite(value) ? value.toFixed(1) : '—';
    const xyz = valid && Array.isArray(state?.pose) ? state.pose.slice(0, 3).map(format).join(' / ') : '—';
    $('xyz').innerHTML = `${xyz} <small>mm</small>`;
    $('gap').innerHTML = `${valid ? format(state?.gap) : '—'} <small>mm</small>`;
    $('actual-seed').textContent = Number.isInteger(state?.seed) ? String(state.seed) : '—';
    const selectedAgent = phase === 'ready' ? $('agent').value : state?.agent;
    const agentName = selectedAgent === 'codex' ? 'Codex' : selectedAgent === 'claude' ? 'Claude' : '';
    $('actual-agent').textContent = [agentName, state?.model].filter(Boolean).join(' · ') || '—';
    const actual = state?.catalog?.find(task => task.id === state.task);
    $('actual-task').textContent = actual ? taskLabel(actual) : '—';
    const graded = phase === 'done' && typeof state.success === 'boolean';
    $('success').textContent = graded ? (state.success ? t('성공', 'Success') : t('미성공', 'Not successful')) : '—';
    const note = graded && state.judge_note ? tr(state.judge_note) : '';
    $('judge-note').hidden = !note;
    $('judge-note').textContent = note;
    $('reply').textContent = state?.reply || '—';
    const eventList = $('events'), eventsKey = JSON.stringify(state?.events || []);
    if (eventsKey !== lastEvents) {
      const atBottom = eventList.scrollHeight - eventList.scrollTop - eventList.clientHeight < 24;
      lastEvents = eventsKey; eventList.replaceChildren();
      if (state?.events?.length) state.events.forEach(event => { const row = document.createElement('div'); row.textContent = event; eventList.appendChild(row); });
      else eventList.textContent = '—';
      if (atBottom) eventList.scrollTop = eventList.scrollHeight;
    }
    $('error').textContent = state?.error || '';
    if (phase === 'ready' && !available.codex && !available.claude) {
      $('run-hint').textContent = t('Codex 또는 Claude Code를 설치하고 .env에 해당 API 키를 넣으세요.',
        'Install Codex or Claude Code and set its API key in .env.');
    }
    if (currentPanel) panel(currentPanel);
  }
  async function poll() {
    if (pollActive) return;
    pollActive = true;
    try { state = await request('/api/state'); online = true;
      if (!initialized) {
        loadTasks(state.task);
        $('prompt').value = defaultPrompt();
        $('agent').value = state.phase === 'ready' ?
          (state.agents?.codex ? 'codex' : 'claude') : state.agent;
        $('seed').value = state.fixed_seed ?? ''; initialized = true;
      }
    }
    catch (_) { online = false; }
    finally { pollActive = false; render(); }
  }
  function schedulePreview() {
    clearTimeout(previewTimer);
    if (!online || state?.phase !== 'ready') return;
    const version = ++previewVersion;
    previewPending = true; render();
    previewTimer = setTimeout(() => {
      let seed;
      try { seed = seedValue(); }
      catch (error) { previewPending = false; notify(error.message); render(); return; }
      const task = $('task').value;
      previewQueue = previewQueue.catch(() => {}).then(async () => {
        if (version !== previewVersion) return;
        try {
          await request('/api/preview', {task, seed});
          await poll();
          if (version === previewVersion) { previewPending = false; render(); }
        } catch (error) { if (version === previewVersion) { previewPending = false; notify(error.message); render(); } }
      });
    }, 450);
  }
  document.querySelectorAll('[data-panel]').forEach(button => button.addEventListener('click', () => panel(currentPanel === button.dataset.panel ? null : button.dataset.panel)));
  $('close-panel').addEventListener('click', () => panel(null));
  $('gate').addEventListener('click', () => panel('run'));
  $('language').addEventListener('change', event => {
    const wasDefault = $('prompt').value === defaultPrompt();
    lang = event.target.value;
    loadTasks($('task').value);
    if (wasDefault) $('prompt').value = defaultPrompt();
    translate();
  });
  $('view').addEventListener('change', render);
  $('agent').addEventListener('change', render);
  $('task').addEventListener('change', () => {
    $('prompt').value = defaultPrompt();
    showCriteria();
    schedulePreview();
  });
  $('prompt').addEventListener('input', render);
  $('seed').addEventListener('input', schedulePreview);
  $('start').addEventListener('click', () => {
    try {
      const seed = seedValue();
      const goal = $('prompt').value;
      action('/api/start', {task: $('task').value, prompt: goal, seed, agent: $('agent').value});
    }
    catch (error) { notify(error.message); }
  });
  $('stop').addEventListener('click', () => action('/api/stop', {}));
  $('repeat').addEventListener('click', () => action('/api/reset?reuse_seed=true', {}));
  $('reset').addEventListener('click', () => action('/api/reset', {}));
  $('toast-close').addEventListener('click', () => notify(''));
  document.addEventListener('keydown', event => {
    if (event.key === 'Escape' && event.ctrlKey) { event.preventDefault(); if (online) $('stop').click(); }
    else if (event.key === 'Escape') panel(null);
    else if (event.code === 'Space' && !event.repeat && !/^(INPUT|TEXTAREA|SELECT|BUTTON)$/.test(document.activeElement.tagName)) { event.preventDefault(); if (online) $('stop').click(); }
  });
  async function watch() {
    await poll();
    setTimeout(watch, state?.phase === 'running' ? 150 : 700);
  }
  translate(); panel('run'); watch();
})();
