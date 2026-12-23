(() => {
  'use strict';
  const $ = (selector, target = document) => target.querySelector(selector);
  const all = (selector, target = document) => Array.from(target.querySelectorAll(selector));
  const root = document.documentElement;
  const on = (control, active) => control.setAttribute('aria-pressed', String(active));
  const { normalize } = guideSearch;
  const storage = {
    get(key) {
      try { return localStorage.getItem('task-zen-guide-' + key); } catch { return null; }
    },
    set(key, value) {
      try { localStorage.setItem('task-zen-guide-' + key, value); } catch { /* Private browsing. */ }
    }
  };
  let noticeTimer;
  function notice(message) {
    const toast = $('.toast');
    clearTimeout(noticeTimer);
    toast.textContent = message;
    noticeTimer = setTimeout(() => { toast.textContent = ''; }, 2400);
  }

  // A deterministic practice task. No keyboard interception, storage or network requests.
  const walk = $('.walkthrough');
  if (walk) {
    const views = {
      touch: [
        ['Tap + in Today, choose Single and check the preview.', 'Choose a trail #daytrip due today', 'Add'],
        ['Open Portals, then Projects. The task you added to Today is also in daytrip.', 'Today   ·   Choose a trail', 'Open daytrip'],
        ['The project and Today show the same task. Tap the circle to finish it.', 'Choose a trail   ·   Today', 'Check it off'],
        ['The task moves to Completed. Tap Undo before your next edit to bring it back.', 'Choose a trail', 'Undo']
      ],
      desktop: [
        ['Press Shift-Command-N for Quick Add. Enter this line, check the preview and choose Add.', 'Choose a trail #daytrip due today', 'Add'],
        ['Press Command-F. Search for “trail” and press Return to find your task.', 'trail', 'Find task'],
        ['Select the row and press Space, or click the circle beside its title.', 'Choose a trail   ·   Today', 'Check it off'],
        ['Use Undo before your next edit to bring it back. You can also press Command-Z.', 'Choose a trail', 'Undo']
      ],
      prompt: [
        ['Choose Terminal in the app. Type this at the prompt and press Return.', 'add Choose a trail #daytrip due today', 'Return'],
        ['Use the task number shown in your list. In this example it’s 12.', 'show 12', 'Return'],
        ['Type done followed by the number. You can also tap the brackets in the list.', 'done 12', 'Return'],
        ['The same change shows up in Calm. Type undo to bring the task back.', 'undo', 'Return']
      ],
      mac: [
        ['Run todo-zen --local tui in a shell, then press a to add.', 'Choose a trail #daytrip due today', 'Return'],
        ['Press v to search projects. Type daytrip, then press Return.', 'daytrip', 'Return'],
        ['Use ↑ and ↓ to select the task, then press Space to finish it.', 'Choose a trail   ·   Today', 'Space'],
        ['Press u to undo, or q to leave the dashboard. Your tasks stay on this Mac.', 'Choose a trail', 'Undo with u']
      ]
    };
    let view = 'touch';
    let step = 0;
    const links = {
      touch: ['#add-your-first-task', 'Try it in the app'],
      desktop: ['mac.html#try-the-mac-app', 'Try it on Mac'],
      prompt: ['commands.html', 'See all commands'],
      mac: ['#start-from-a-mac-keyboard', 'Install the commands']
    };
    const render = () => {
      const [instruction, example, action] = views[view][step];
      walk.dataset.mode = view;
      walk.dataset.step = String(step);
      $('#walk-step').textContent = step === 3 ? 'Done' : '0' + (step + 1) + ' / 03';
      $('#walk-title').textContent = ['Add one task', 'Find it again', 'Finish the task', 'You’re done'][step];
      $('#walk-instruction').textContent = instruction;
      $('#walk-example').textContent = example;
      $('#walk-next').textContent = action;
      $('#walk-link').setAttribute('href', links[view][0]);
      $('#walk-link').firstChild.textContent = links[view][1] + ' ';
      all('[data-walk]', walk).forEach(button => on(button, button.dataset.walk === view));
    };
    all('[data-walk]', walk).forEach(button => button.addEventListener('click', () => {
      view = button.dataset.walk;
      step = 0;
      render();
    }));
    $('#walk-next').addEventListener('click', () => { step = step === 3 ? 2 : step + 1; render(); });
    $('#walk-restart').addEventListener('click', () => { step = 0; render(); });
    render();
  }

  const theme = $('[data-theme]');
  function setMode(mode) {
    root.dataset.mode = mode;
    const next = mode === 'dark' ? 'light' : 'dark';
    theme.title = 'Switch to ' + next + ' mode';
    theme.setAttribute('aria-label', theme.title);
  }
  setMode(root.dataset.mode);
  theme.addEventListener('click', () => {
    setMode(root.dataset.mode === 'dark' ? 'light' : 'dark');
    storage.set('theme', root.dataset.mode);
  });
  matchMedia('(prefers-color-scheme: dark)').addEventListener('change', event => {
    if (!storage.get('theme')) setMode(event.matches ? 'dark' : 'light');
  });

  const menu = $('#menu');
  const toggle = $('#toggle-menu');
  function setMenu(open) {
    menu.classList.toggle('open', open);
    toggle.setAttribute('aria-expanded', String(open));
  }
  toggle.addEventListener('click', () => {
    const show = !menu.classList.contains('open');
    setMenu(show);
    if (show) $('a', menu).focus();
  });
  function dismissMenus(target) {
    if (!menu.contains(target) && !toggle.contains(target)) setMenu(false);
    all('.jump-nav details[open]').forEach(el => { if (!el.contains(target)) el.open = false; });
  }
  document.addEventListener('focusin', event => dismissMenus(event.target));
  document.addEventListener('click', event => {
    dismissMenus(event.target);
    if (event.target.closest('.jump-nav a')) event.target.closest('details').open = false;
  });
  document.addEventListener('keydown', event => {
    if (event.key !== 'Escape') return;
    if (menu.classList.contains('open')) {
      setMenu(false);
      toggle.focus();
    }
    const entry = $('.jump-nav details[open]');
    if (entry) {
      entry.open = false;
      $('summary', entry).focus();
    }
  });

  // Decorative scene changes load one image at a time, only on request.
  function landscape() {
    const frames = $('.landscapes');
    const options = all('span', $('#scene-options').content);
    let wanted = 0;
    let shown = 0;
    let ticket = 0;
    all('[data-step]').forEach(button => button.addEventListener('click', async () => {
      const id = ++ticket;
      wanted = (wanted + Number(button.dataset.step) + options.length) % options.length;
      const option = options[wanted];
      if (shown === wanted) return;
      const next = new Image();
      next.alt = '';
      next.src = option.dataset.file;
      try { await next.decode(); } catch {
        if (id === ticket) { wanted = shown; notice('Couldn’t load this scene. Try again.'); }
        return;
      }
      if (id !== ticket) return;
      const last = $('.active', frames);
      frames.append(next);
      shown = wanted;
      $('.scenes a span').textContent = option.textContent;
      // Commit a start frame before fading. CSS disables the transition for reduced motion.
      next.getBoundingClientRect();
      next.classList.add('active');
      last.classList.remove('active');
      setTimeout(() => last.remove(), 1300);
    }));
    function layout(type) {
      $('.shelves').classList.toggle('compact', type === 'list');
      all('[data-layout]').forEach(button => on(button, button.dataset.layout === type));
    }
    layout(storage.get('layout') === 'list' ? 'list' : 'grid');
    all('[data-layout]').forEach(button => button.addEventListener('click', () => {
      layout(button.dataset.layout);
      storage.set('layout', button.dataset.layout);
    }));
    const practice = $('.practice');
    function setPractice(complete) {
      on(practice, complete);
      practice.setAttribute('aria-label', complete ? 'Reopen practice task' : 'Complete practice task');
      $('.preview').classList.toggle('complete', complete);
    }
    practice.addEventListener('click', () => setPractice(practice.getAttribute('aria-pressed') !== 'true'));
    const examples = {
      bills: [$('.prompt code').textContent, $('.preview strong').textContent, $('.preview div span').textContent],
      call: ['Call Kai tomorrow at 4 pm, remind me 30 minutes before', 'Call Kai', 'Tomorrow at 4 PM · Alert at 3:30 PM'],
      proof: ['Send proofs #studio @print due Friday ~high est:20m [pin]', 'Send proofs', 'Studio · Friday · High · 20 min · Pinned']
    };
    all('[data-example]').forEach(button => button.addEventListener('click', () => {
      all('[data-example]').forEach(el => on(el, el === button));
      const [code, title, details] = examples[button.dataset.example];
      $('.prompt code').textContent = code;
      $('.preview strong').textContent = title;
      $('.preview div span').textContent = details;
      setPractice(false);
    }));
  }
  if ($('.landscapes')) landscape();

  all('[data-locate]').forEach(button => button.addEventListener('click', () => {
    all('[data-locate]').forEach(option => on(option, option === button));
    all('[data-spot]').forEach(spot => spot.toggleAttribute('hidden', spot.dataset.spot !== button.dataset.locate));
    all('[data-tip]').forEach(tip => { tip.hidden = tip.dataset.tip !== button.dataset.locate; });
  }));

  const showSide = button => {
    all('[data-place]').forEach(item => on(item, item === button));
    all('[data-display]').forEach(item => { item.hidden = item.dataset.display !== button.dataset.place; });
  };
  all('[data-place]').forEach(button => button.addEventListener('click', () => showSide(button)));
  if ($('[data-place]')) showSide($('[data-place]'));

  // A single sample row, independent controls per action and the same short
  // recordings as the app. No autoplay, microphone, saved settings or task data.
  const lab = $('.effect-lab');
  if (lab) {
    const choices = { done: 'fade', delete: 'blink', blocked: 'frost' };
    const sounds = { fade: 'Check', ash: 'Embers', blink: 'Blink', frost: 'Frost' };
    const seconds = { fade: 0.91, ash: 1.16, blink: 0.65, frost: 1.08, off: 0 };
    const presets = {};
    const actionButtons = all('[data-action]', lab);
    const effect = $('[name=effect]', lab);
    const speed = $('[name=speed]', lab);
    const tone = $('[name=tone]', lab);
    const task = $('.demo-task', lab);
    const playButton = $('.play-effect', lab);
    const status = $('.demo-status', lab);
    const reduced = matchMedia('(prefers-reduced-motion: reduce)');
    const player = new Audio();
    player.preload = 'none';
    let action = 'done';
    let generation = 0;
    let timeout;
    let animations = [];
    const reset = () => {
      generation++;
      clearTimeout(timeout);
      player.pause();
      animations.forEach(item => item.cancel());
      animations = [];
      lab.classList.remove('show-result');
    };
    const chosenAudio = () => {
      if (tone.value === 'silent') return null;
      const key = tone.value === 'match' ? sounds[effect.value] || sounds[choices[action]] : tone.value;
      return all('option', tone).find(entry => entry.value === key);
    };
    const syncPreview = () => {
      reset();
      presets[action] = [effect.value, speed.value, tone.value];
      lab.dataset.demoAction = action;
      speed.disabled = effect.value === 'off' || reduced.matches;
      const selected = chosenAudio();
      $('#effect-sound').textContent = selected ? 'Plays ' + selected.value : 'Silent';
      $('span', playButton).textContent = 'Preview ' + action;
      status.textContent = reduced.matches ? 'Reduce Motion is on. The sample will stay still.' :
        'Only this example changes. Your tasks and settings stay as they are.';
    };
    actionButtons.forEach(button => button.addEventListener('click', () => {
      actionButtons.forEach(option => on(option, button === option));
      action = button.dataset.action;
      [effect.value, speed.value, tone.value] = presets[action] || [choices[action], '1', 'match'];
      syncPreview();
    }));
    all('select', lab).forEach(field => field.addEventListener('change', syncPreview));
    reduced.addEventListener('change', syncPreview);
    window.addEventListener('pagehide', reset);
    syncPreview();

    function draw(fx, total) {
      const keep = action === 'blocked';
      const delay = action === 'done' ? total * 0.24 : 0;
      const duration = total - delay;
      function tween(el, frames, options = {}) {
        animations.push(el.animate(frames, { duration, delay, fill: 'forwards', easing: 'ease-in-out', ...options }));
      }
      const leave = (el, frames, final) => {
        if (keep) {
          const leaving = frames.map((frame, index) => ({
            ...frame, offset: (frame.offset ?? index / (frames.length - 1)) * 0.72
          }));
          tween(el, [...leaving, { ...frames[0], offset: 1 }]);
        } else tween(el, [...frames, { ...final, offset: 1 }]);
      };
      if (action === 'done') {
        tween($('.demo-strike', lab), [{ transform: 'scaleX(0)' }, { transform: 'scaleX(1)' }],
          { delay: 0, duration: total * 0.32 });
      }
      if (fx === 'fade') {
        leave(task, [{ transform: 'none', opacity: 1 },
          { transform: 'scale(.97) translateY(-4px)', opacity: keep ? 0.27 : 0.1, offset: 0.88 }], { opacity: 0 });
      } else if (fx === 'blink') {
        leave(task, [{ transform: 'none', opacity: 1 },
          { transform: 'scale(.9,.01)', opacity: 0, offset: 0.53 }], { opacity: 0, transform: 'scale(.9,.01)' });
        tween($('.demo-glint', lab), [{ opacity: 0 }, { opacity: 1, transform: 'scaleX(.93)', offset: 0.43 },
          { opacity: 0.94, transform: 'scaleX(.017)', offset: 0.77 }, { opacity: 0, transform: 'scaleX(0)' }]);
      } else if (fx === 'frost') {
        tween($('.demo-frost', lab), [{ opacity: 0, clipPath: 'circle(0 at 0 80%)' },
          { opacity: 1, clipPath: 'circle(118% at 0 80%)', offset: 0.61 },
          { opacity: 0, clipPath: 'circle(118% at 0 80%)' }]);
        if (!keep) tween(task, [{ opacity: 1, offset: 0.62 }, { opacity: 0 }]);
      } else if (fx === 'ash') {
        leave(task, [
          { clipPath: 'polygon(0% 0%,100% 0%,100% 100%,0% 100%,0% 45%)' },
          { clipPath: 'polygon(100% 0%,100% 0%,100% 100%,100% 100%,100% 45%)', offset: 0.88 }
        ], { opacity: 0, clipPath: 'inset(0 0 0 100%)' });
        all('.demo-embers i', lab).forEach((grain, i) => {
          const fraction = i / 44;
          grain.style.left = fraction * 92 + '%';
          grain.style.top = 24 + (i * 31 % 66) + '%';
          tween(grain, [{ opacity: 0, transform: 'scale(.6)' }, { opacity: 0.95, offset: 0.26 },
            { opacity: 0, transform: 'translate(18px,-' + (13 + i * 13 % 34) + 'px) scale(.4)' }],
            { delay: delay + fraction * duration * 0.65, duration: duration * 0.35 });
        });
      }
    }

    playButton.addEventListener('click', () => {
      reset();
      const token = generation;
      const selected = chosenAudio();
      const fx = effect.value;
      status.textContent = {
        done: 'Done. This sample leaves Today. You can choose to keep completed rows.',
        blocked: 'Blocked. The task stays open until you finish or delete it.',
        delete: 'Deleted in the example. In Task Zen you confirm before a task leaves the list.'
      }[action];
      if (selected) {
        player.src = selected.dataset.file;
        player.play().catch(() => {
          if (token === generation) status.textContent = 'This browser could not play the chime. Try the in-app preview.';
        });
      }
      lab.classList.add('show-result');
      const duration = (seconds[fx] + (action === 'done' ? 0.32 : 0)) * Number(speed.value) * 1000;
      if (fx !== 'off' && !reduced.matches && task.animate) draw(fx, duration);
      timeout = setTimeout(() => {
        animations.forEach(item => item.cancel());
        animations = [];
        lab.classList.remove('show-result');
      }, Math.max(1200, duration + 560));
    });
  }

  const layouts = all('[data-widget-layout]');
  function showLayout(button) {
    layouts.forEach(option => on(option, option === button));
    all('[data-setup]').forEach(panel => { panel.hidden = panel.dataset.setup !== button.dataset.widgetLayout; });
  }
  if (layouts.length) {
    layouts.forEach(button => button.addEventListener('click', () => showLayout(button)));
    showLayout(layouts[0]);
  }

  const zoom = $('#zoom');
  all('[data-zoom]').forEach(link => link.addEventListener('click', event => {
    if (event.metaKey || event.ctrlKey || event.shiftKey) return;
    event.preventDefault();
    const img = $('img', link).cloneNode();
    img.loading = 'eager';
    const highlight = $('[data-spot]:not([hidden])', link);
    if (highlight) {
      const map = document.createElement('div');
      map.className = 'device';
      const marker = $('.device svg', link.closest('.control-demo')).cloneNode(false);
      marker.append(highlight.cloneNode());
      img.alt = $('[data-locate][aria-pressed=true] strong').textContent + ' highlighted on Today.';
      map.append(img, marker);
      $('#large-image').replaceChildren(map);
    } else $('#large-image').replaceChildren(img);
    zoom.showModal();
  }));
  all('dialog').forEach(dialog => {
    $('[data-close]', dialog).addEventListener('click', () => dialog.close());
    dialog.addEventListener('click', event => {
      if (event.target !== dialog) return;
      const bounds = dialog.getBoundingClientRect();
      if (event.clientX < bounds.left || event.clientX > bounds.right ||
          event.clientY < bounds.top || event.clientY > bounds.bottom) dialog.close();
    });
  });
  all('audio,video').forEach(player => {
    player.addEventListener('play', () => {
      all('audio,video').forEach(other => { if (other !== player) other.pause(); });
    });
  });
  all('a[href^="samples/"]').forEach(link => { link.download = link.getAttribute('href').split('/').pop(); });
  $('[data-print]')?.addEventListener('click', () => window.print());

  function commandFilter() {
    const field = $('#filter');
    const isPrompt = document.body.dataset.page === 'commands';
    const groups = all('.part').map(part => {
      const heading = $('h2', part);
      const rows = all('tbody tr', part);
      const detail = normalize(heading.textContent);
      if (rows.length && isPrompt) {
        $('table', part).classList.add('commands-table');
        rows.forEach(row => {
          const button = $('#copy-action').content.firstElementChild.cloneNode(true);
          button.setAttribute('aria-label', 'Copy ' + $('code', row).textContent);
          $('td', row).append(button);
        });
      }
      return { part, detail, rows, links: all('a[href="#' + heading.id + '"]'),
        labels: rows.map(row => normalize(row.textContent)) };
    });
    const singular = isPrompt ? 'command' : 'shortcut';
    function apply() {
      const query = normalize(field.value);
      const words = query.split(' ');
      let total = 0;
      for (const {part, detail, rows, links, labels} of groups) {
        let visible = 0;
        rows.forEach((row, i) => {
          row.hidden = !words.every(word => labels[i].includes(word) || detail.includes(word));
          if (!row.hidden) visible++;
        });
        total += visible;
        part.hidden = !!query && !visible;
        links.forEach(a => { a.hidden = part.hidden; });
      }
      $('#empty-state').hidden = total > 0;
      $('#filter-total').textContent = total + ' ' + singular + (total === 1 ? '' : 's');
    }
    const clear = () => { field.value = ''; apply(); };
    field.addEventListener('input', apply);
    field.addEventListener('keydown', event => {
      if (event.key === 'Escape' && field.value) { event.preventDefault(); clear(); }
    });
    $('#empty-state button').addEventListener('click', () => { clear(); field.focus(); });
    window.addEventListener('hashchange', () => {
      if (document.querySelector(':target')?.closest('[hidden]')) {
        clear();
        document.querySelector(':target').scrollIntoView();
      }
    });
    apply();
    return clear;
  }
  const clearFilter = $('#filter') ? commandFilter() : null;

  all('[data-copy]').forEach(button => button.addEventListener('click', async () => {
    const code = $('code', button.closest('.snippet,td'));
    try {
      await navigator.clipboard.writeText(code.textContent);
      button.classList.add('success');
      notice('Copied to clipboard');
      setTimeout(() => button.classList.remove('success'), 1700);
    } catch {
      const range = document.createRange();
      range.selectNodeContents(code);
      const selection = window.getSelection();
      selection.removeAllRanges();
      selection.addRange(range);
      notice('Text selected. Use Copy on your device.');
    }
  }));

  function outline() {
    const nav = $('.outline-nav nav');
    const links = all('a', nav);
    const targets = links.map(a => document.getElementById(a.hash.slice(1)));
    let current;
    let pending = false;
    function reflect() {
      pending = false;
      const top = $('.masthead').offsetHeight + 60;
      const end = window.scrollY + innerHeight >= root.scrollHeight - 2;
      let next;
      for (let i = 0; i < targets.length; i++) {
        if (links[i].hidden) continue;
        if (!next || targets[i].getBoundingClientRect().top <= top || end) next = links[i];
      }
      if (current === next) return;
      current?.removeAttribute('aria-current');
      current = next;
      current?.setAttribute('aria-current', 'location');
    }
    function update() {
      if (!pending) requestAnimationFrame(reflect);
      pending = true;
    }
    window.addEventListener('scroll', update, { passive: true });
    window.addEventListener('resize', update);
    $('#filter')?.addEventListener('input', update);
    $('#empty-state')?.addEventListener('click', update);
    const rail = $('.chapters');
    const page = $('a[aria-current]', rail);
    if (page && page.offsetTop + 80 > rail.clientHeight) rail.scrollTop = page.offsetTop - rail.clientHeight / 2;
    reflect();
  }
  if ($('.outline-nav')) outline();

  // The bundled index is plain data. No page content or search text leaves the browser.
  const box = $('#search-box');
  const input = $('#search-input');
  const results = $('#results');
  const meta = $('#search-count');
  const index = window.guideIndex || [];
  const matches = guideSearch.prepare(index);
  let active = -1;
  function select(i, scroll = true) {
    const count = results.childElementCount;
    if (!count) return;
    results.children[active]?.setAttribute('aria-selected', 'false');
    active = (i + count) % count;
    const result = results.children[active];
    result.setAttribute('aria-selected', 'true');
    input.setAttribute('aria-activedescendant', result.id);
    if (scroll) result.scrollIntoView({ block: 'nearest' });
  }
  function showMatches() {
    const query = normalize(input.value);
    const found = matches(query);
    active = -1;
    input.removeAttribute('aria-activedescendant');
    results.replaceChildren();
    if (!index.length) {
      meta.textContent = 'Search index unavailable. Use the guide links on the home page.';
      return;
    }
    if (!found.length) {
      meta.textContent = 'No results. Try a shorter phrase such as “alerts”, “iCloud” or “focus”.';
      return;
    }
    meta.textContent = !query ? 'Popular guides' : found.length > 18 ? 'Top 18 matches' :
      found.length + (found.length === 1 ? ' result' : ' results');
    found.slice(0, 18).forEach((entry, i) => {
      const link = document.createElement('a');
      link.setAttribute('role', 'option');
      link.setAttribute('aria-selected', 'false');
      link.href = entry.href;
      link.tabIndex = -1;
      link.id = 'result-' + i;
      const heading = document.createElement('strong');
      const context = document.createElement('span');
      heading.textContent = entry.title;
      const pos = query ? entry.body.indexOf(query) : -1;
      const excerpt = pos > 70 ? '…' + entry.text.slice(pos - 22, pos + 110) : entry.text.slice(0, 130);
      context.textContent = entry.group + (excerpt ? ' · ' + excerpt : '');
      link.append(heading, context);
      link.addEventListener('click', () => {
        if (link.pathname === location.pathname) {
          clearFilter?.();
          if (link.hash === location.hash) document.querySelector(':target')?.scrollIntoView();
        }
        box.close();
      });
      link.addEventListener('pointermove', event => {
        if (event.pointerType === 'mouse' && active !== i) select(i, false);
      });
      results.append(link);
    });
    results.scrollTop = 0;
    select(0, false);
  }
  function openSearch() {
    if (box.open) return;
    input.value = '';
    showMatches();
    box.showModal();
    input.focus();
  }
  all('[data-search]').forEach(button => button.addEventListener('click', openSearch));
  if (!/Mac|iPhone|iPad/.test(navigator.platform)) $('[data-shortcut]').textContent = 'Ctrl K';
  input.addEventListener('input', showMatches);
  input.addEventListener('keydown', event => {
    if (event.isComposing) return;
    if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
      event.preventDefault();
      select(active + (event.key === 'ArrowDown' ? 1 : -1));
    } else if (event.key === 'Enter') {
      event.preventDefault();
      results.children[active]?.click();
    }
  });
  document.addEventListener('keydown', event => {
    if (event.isComposing || event.altKey || $('dialog[open]')) return;
    if (((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === 'k') ||
        (event.key === '/' && !event.target.matches('input,textarea,[contenteditable]'))) {
      event.preventDefault();
      openSearch();
    }
  });
})();
