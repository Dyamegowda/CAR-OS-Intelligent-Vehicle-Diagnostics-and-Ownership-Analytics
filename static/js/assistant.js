(() => {
  const byId = id => document.getElementById(id);
  const chat = byId('car-chat');
  const launcher = byId('ask-car');
  const positionKey = 'carOS.launcherPosition';

  function place(node, x, y) {
    const maxX = document.documentElement.clientWidth - node.offsetWidth - 8;
    const maxY = document.documentElement.clientHeight - node.offsetHeight - 8;
    node.style.left = Math.max(8, Math.min(maxX, x)) + 'px';
    node.style.top = Math.max(8, Math.min(maxY, y)) + 'px';
  }

  function savePosition() {
    const {left, top} = launcher.getBoundingClientRect();
    sessionStorage.setItem(positionKey, JSON.stringify({left, top}));
  }

  function enableDrag(handle, node) {
    let start;
    let moved = false;
    handle.addEventListener('pointerdown', event => {
      if (!event.isPrimary || event.button !== 0) return;
      const rect = node.getBoundingClientRect();
      start = {x: event.clientX, y: event.clientY, left: rect.left, top: rect.top};
      moved = false;
      handle.setPointerCapture(event.pointerId);
    });
    handle.addEventListener('pointermove', event => {
      if (!start || !handle.hasPointerCapture(event.pointerId)) return;
      const dx = event.clientX - start.x;
      const dy = event.clientY - start.y;
      if (!moved && Math.hypot(dx, dy) < 6) return;
      moved = true;
      place(node, start.left + dx, start.top + dy);
    });
    handle.addEventListener('lostpointercapture', () => {
      start = null;
      if (moved && node === launcher) savePosition();
    });
    // Browsers can dispatch a click immediately after a drag ends.
    handle.addEventListener('click', event => {
      if (moved && event.detail > 0) event.stopImmediatePropagation();
    });
  }

  enableDrag(launcher, launcher);
  enableDrag(byId('chat-title'), chat);
  const restored = JSON.parse(sessionStorage.getItem(positionKey) || 'null');
  if (restored) place(launcher, restored.left, restored.top);
  launcher.addEventListener('keydown', event => {
    const steps = {ArrowLeft: [-16, 0], ArrowRight: [16, 0], ArrowUp: [0, -16], ArrowDown: [0, 16]};
    if (!steps[event.key]) return;
    event.preventDefault();
    const [dx, dy] = steps[event.key];
    const rect = launcher.getBoundingClientRect();
    place(launcher, rect.left + dx, rect.top + dy);
    savePosition();
  });
  window.addEventListener('resize', () => {
    for (const node of [launcher, chat]) {
      if (!node.style.left || !node.offsetWidth) continue;
      const {left, top} = node.getBoundingClientRect();
      place(node, left, top);
    }
  });
  const log = byId('chat-log');
  const vehicle = byId('chat-vehicle');
  const input = byId('chat-message');
  const form = byId('chat-form');
  const review = byId('car-review');
  const historyKey = 'carOS.history';
  const draftKey = 'carOS.draft';
  let history = JSON.parse(sessionStorage.getItem(historyKey) || '[]');
  let loaded = false;
  let busy = false;

  function element(parent, tag, text) {
    const node = document.createElement(tag);
    node.textContent = text;
    parent.append(node);
    return node;
  }

  function button(parent, label, callback) {
    const control = element(parent, 'button', label);
    control.type = 'button';
    control.addEventListener('click', callback);
  }

  async function api(url, data) {
    const response = await fetch(url, data ? {
      method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(data)
    } : {});
    if (!response.ok) {
      const error = await response.json().catch(() => ({}));
      throw new Error(error.message || 'Request failed. Check your input and retry.');
    }
    return response.json();
  }

  function render(entry) {
    const article = element(log, 'article', entry.message);
    if (entry.user) article.className = 'user';
    if (entry.table) {
      const table = element(article, 'table', '');
      entry.table.forEach((row, index) => {
        const tr = element(table, 'tr', '');
        row.forEach(cell => element(tr, index ? 'td' : 'th', cell));
      });
    }
    if (entry.actions?.length || entry.choices?.length) {
      const group = element(article, 'div', '');
      group.className = 'chat-actions';
      for (const option of entry.choices || []) {
        button(group, option.label, () => {
          vehicle.value = option.id;
          ask(entry.question, true);
        });
      }
      for (const action of entry.actions || []) {
        button(group, action.label, () => {
          if (!/^\/(?!\/)/.test(action.url)) return;
          if (Object.keys(action.fields).length) {
            sessionStorage.setItem(draftKey, JSON.stringify(action));
          }
          location.assign(action.url);
        });
      }
    }
    log.scrollTop = log.scrollHeight;
  }

  function remember(entry) {
    history = [...history, entry].slice(-20);
    sessionStorage.setItem(historyKey, JSON.stringify(history));
    render(entry);
  }

  async function ask(question, resolved = false) {
    if (!question || busy) return;
    busy = true;
    form.querySelector('button').disabled = true;
    vehicle.disabled = true;
    remember({message: question, user: true});
    input.value = '';
    try {
      const answer = await api('/api/chat', {message: question, vehicle_id: vehicle.value, resolved});
      if (answer.vehicle_id !== undefined) vehicle.value = answer.vehicle_id;
      remember({...answer, question});
    } catch (error) {
      render({message: error.message});
    } finally {
      busy = false;
      vehicle.disabled = false;
      form.querySelector('button').disabled = false;
      input.focus();
    }
  }

  async function open(question) {
    chat.showModal();
    const rect = launcher.getBoundingClientRect();
    const x = rect.left > innerWidth / 2 ? rect.left - chat.offsetWidth - 12 : rect.right + 12;
    place(chat, x, rect.top + (rect.height - chat.offsetHeight) / 2);
    if (!loaded) {
      try {
        const cars = await api('/api/chat/vehicles');
        cars.forEach(car => vehicle.add(new Option(car.label, car.id)));
        vehicle.value = byId('vehicle_id')?.value || chat.dataset.vehicle || '';
        loaded = true;
      } catch (error) {
        render({message: error.message});
        return;
      }
    }
    log.scrollTop = log.scrollHeight;
    input.focus();
    if (question) ask(question);
  }

  const prompts = {
    vehicles: ['Explain score', 'Add vehicle', 'Assign driver'],
    drivers: ['Show drivers', 'Assign driver', 'Add driver'],
    maintenance: ['Overdue service', 'Log service', 'Import history'],
    trips: ['Trip costs', 'Log trip', 'Add parking to trip'],
    fuel: ['Fuel logs', 'Log fuel'],
    expenses: ['Add expense', 'Compare costs this month'],
    diagnostics: ['Latest fault', 'Log diagnostic', 'Import CSV'],
    valuation: ['Resale value', 'Explain recommendation'],
    decisions: ['Explain recommendation', 'Explain score'],
    reports: ['Compare costs last month', 'Fleet costs this month']
  };
  const defaults = ['Needs attention', 'Overdue service', 'Compare costs', 'Log trip'];
  for (const prompt of prompts[location.pathname.split('/')[1]] || defaults) {
    button(byId('chat-prompts'), prompt, () => ask(prompt));
  }
  launcher.onclick = () => open();
  byId('chat-close').onclick = () => chat.close();
  byId('chat-clear').onclick = () => {
    history = [];
    sessionStorage.removeItem(historyKey);
    log.replaceChildren();
  };
  document.querySelectorAll('[data-ask]').forEach(control => {
    control.onclick = () => open(control.dataset.ask);
  });
  form.onsubmit = event => {
    event.preventDefault();
    ask(input.value.trim());
  };
  history.forEach(render);
  const success = document.querySelector('.flash-msg.success');
  const submitted = sessionStorage.getItem('carOS.submitted');
  sessionStorage.removeItem('carOS.submitted');
  if (submitted && success && history.length) {
    remember({message: success.textContent.trim(), actions: [
      {label: 'View saved record', url: location.pathname + location.search + location.hash, fields: {}}
    ]});
  }
  if (!history.length) render({message: 'Choose a vehicle or ask about the fleet.'});

  const draft = JSON.parse(sessionStorage.getItem(draftKey) || 'null');
  sessionStorage.removeItem(draftKey);
  const editor = document.querySelector('#main-content form[method="post" i][action$="/add"], #main-content form[method="post" i][action*="/drivers/add"], #main-content form[method="post" i][action$="/drivers/assign"]');
  if (!editor || editor.id === 'add-expense-form') return;
  if (draft && draft.url === location.pathname) {
    for (const [name, value] of Object.entries(draft.fields)) {
      const field = editor.elements.namedItem(name);
      if (!field || !value || field.type === 'hidden') continue;
      field.value = value;
      if (name === 'cost') field.dispatchEvent(new Event('input', {bubbles: true}));
      field.dispatchEvent(new Event('change', {bubbles: true}));
    }
    editor.scrollIntoView({block: 'nearest'});
    editor.querySelector(':invalid')?.focus();
  }

  // Preserve the route's own validation, uploads, ledger updates and redirects.
  const token = document.createElement('input');
  token.type = 'hidden';
  token.name = '_submission';
  token.value = crypto.randomUUID();
  editor.append(token);
  let saving = false;
  let reviewing = false;
  editor.addEventListener('submit', async event => {
    event.preventDefault();
    if (saving || reviewing || !editor.reportValidity()) return;
    reviewing = true;
    const data = new FormData(editor);
    const lines = [];
    for (const field of editor.elements) {
      if (!field.name || field.disabled || field.type === 'hidden' || !field.value) continue;
      if (['checkbox', 'radio'].includes(field.type) && !field.checked) continue;
      const name = field.name.replaceAll('_', ' ').replace('[]', '');
      const value = field.selectedOptions?.[0]?.textContent.trim() || field.files?.[0]?.name || field.value;
      lines.push(name + ' · ' + value);
    }
    try {
      if (editor.id === 'manual-trip-form') {
        const preview = await api('/api/chat/trip-preview', Object.fromEntries(data));
        const extras = data.getAll('expense_amount[]').reduce((sum, n) => sum + Number(n), 0);
        lines.push(preview.message);
        if (preview.fuel != null || extras) {
          lines.push('Trip total · ₹' + (Number(preview.fuel) + extras).toFixed(2));
        }
      }
      if (data.get('quantity') && data.get('cost')) {
        lines.push('Unit price · ₹' + (data.get('cost') / data.get('quantity')).toFixed(2));
      }
      if (editor.action.endsWith('/drivers/assign')) {
        lines.unshift(editor.closest('.card').querySelector('p').textContent);
      }
      byId('review-data').textContent = lines.join('\n');
      review.returnValue = 'edit';
      review.showModal();
      review.onclose = () => {
        reviewing = false;
        if (review.returnValue !== 'save') return;
        saving = true;
        sessionStorage.setItem('carOS.submitted', 'yes');
        HTMLFormElement.prototype.submit.call(editor);
      };
    } catch (error) {
      reviewing = false;
      window.alert(error.message);
    }
  });
  window.addEventListener('pageshow', () => { saving = false; });
})();
