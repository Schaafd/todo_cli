// Apply the saved scheme before the first paint. Storage is optional.
(() => {
  const root = document.documentElement;
  const system = matchMedia('(prefers-color-scheme: dark)');
  let saved;
  try { saved = localStorage.getItem('task-zen-guide-theme'); } catch {}
  root.dataset.mode = saved || (system.matches ? 'dark' : 'light');
  root.classList.add('js');
})();
