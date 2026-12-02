(() => {
  const $ = (id) => document.getElementById(id);
  const STORAGE_KEY = 'metaphor_portal_urls_v1';

  function applyUrls(bizUrl, invUrl, demoUrl) {
    ['heroBizBtn', 'bizLaunchBtn'].forEach((id) => {
      const el = $(id);
      if (el) el.href = bizUrl;
    });
    ['heroInvBtn', 'invLaunchBtn'].forEach((id) => {
      const el = $(id);
      if (el) el.href = invUrl;
    });
    if ($('invDemoBtn') && demoUrl) $('invDemoBtn').href = demoUrl;
    if ($('bizUrlLabel')) $('bizUrlLabel').textContent = bizUrl;
    if ($('invUrlLabel')) $('invUrlLabel').textContent = invUrl;
    if ($('bizUrlInput')) $('bizUrlInput').value = bizUrl;
    if ($('invUrlInput')) $('invUrlInput').value = invUrl;
  }

  async function init() {
    let bizUrl = 'http://127.0.0.1:8502';
    let invUrl = 'http://127.0.0.1:8775';
    let demoUrl = 'https://reaction-lab-demo.onrender.com/';

    try {
      const res = await fetch('/api/config');
      if (res.ok) {
        const cfg = await res.json();
        bizUrl = cfg.products?.consumersim?.url || bizUrl;
        invUrl = cfg.products?.reaction_lab?.url || invUrl;
        demoUrl = cfg.products?.reaction_lab?.demo_url || demoUrl;
      }
    } catch (_) {}

    try {
      const saved = JSON.parse(localStorage.getItem(STORAGE_KEY) || 'null');
      if (saved?.bizUrl) bizUrl = saved.bizUrl;
      if (saved?.invUrl) invUrl = saved.invUrl;
    } catch (_) {}

    applyUrls(bizUrl, invUrl, demoUrl);

    $('urlConfigForm')?.addEventListener('submit', (e) => {
      e.preventDefault();
      const nextBiz = $('bizUrlInput').value.trim() || bizUrl;
      const nextInv = $('invUrlInput').value.trim() || invUrl;
      localStorage.setItem(STORAGE_KEY, JSON.stringify({ bizUrl: nextBiz, invUrl: nextInv }));
      applyUrls(nextBiz, nextInv, demoUrl);
    });
  }

  document.addEventListener('DOMContentLoaded', init);
})();
