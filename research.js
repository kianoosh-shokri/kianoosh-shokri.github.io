/* Presentation only: the HTML remains the complete source for the PDF. */
(() => {
  'use strict';
  const article = document.getElementById('research-content');
  if (!article) return;

  if (window.katex) {
    article.querySelectorAll('.math').forEach(element => {
      let tex = element.textContent.trim();
      if ((tex.startsWith('\\(') && tex.endsWith('\\)')) ||
          (tex.startsWith('\\[') && tex.endsWith('\\]'))) tex = tex.slice(2, -2);
      window.katex.render(tex, element, {
        displayMode: element.classList.contains('display'),
        throwOnError: false,
        trust: false,
        output: 'htmlAndMathml'
      });
    });
  }

  const items = [];
  for (const section of article.querySelectorAll(':scope > .research-section')) {
    const heading = section.querySelector(':scope > h2');
    if (!heading) continue;
    const panel = document.createElement('div');
    panel.className = 'research-panel';
    panel.id = section.id + '-panel';
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'research-toggle';
    button.id = section.id + '-toggle';
    button.setAttribute('aria-controls', panel.id);
    const label = document.createElement('span');
    while (heading.firstChild) label.appendChild(heading.firstChild);
    const icon = document.createElement('span');
    icon.className = 'toggle-icon';
    icon.setAttribute('aria-hidden', 'true');
    button.append(label, icon);
    heading.appendChild(button);
    while (heading.nextSibling) panel.appendChild(heading.nextSibling);
    section.appendChild(panel);
    section.classList.add('is-collapsible');
    const item = { section, button, panel };
    const setOpen = open => {
      button.setAttribute('aria-expanded', String(open));
      panel.hidden = !open;
    };
    item.setOpen = setOpen;
    setOpen(section.id === 'overview');;
    button.addEventListener('click', () => setOpen(button.getAttribute('aria-expanded') !== 'true'));
    items.push(item);
  }

  if (items.length) {
    const controls = document.createElement('div');
    controls.className = 'research-controls';
    controls.setAttribute('role', 'group');
    controls.setAttribute('aria-label', 'Research section display');
    for (const [label, open] of [['Expand all', true], ['Collapse all', false]]) {
      const button = document.createElement('button');
      button.type = 'button';
      button.textContent = label;
      button.addEventListener('click', () => items.forEach(item => item.setOpen(open)));
      controls.appendChild(button);
    }
    article.insertBefore(controls, items[0].section);
  }

  function openTarget() {
    if (!window.location.hash) return;
    let id;
    try { id = decodeURIComponent(window.location.hash.slice(1)); } catch (_) { return; }
    const target = document.getElementById(id);
    if (!target) return;
    const item = items.find(({ section }) => section.contains(target));
    if (item) item.setOpen(true);
    requestAnimationFrame(() => target.scrollIntoView({ block: 'start' }));
  }
  window.addEventListener('hashchange', openTarget);
  article.addEventListener('click', event => {
    const anchor = event.target.closest('a[href^="#"]');
    if (anchor && anchor.hash === window.location.hash) openTarget();
  });
  openTarget();
})();
