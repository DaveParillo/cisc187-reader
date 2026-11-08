// The book's selected mode overrides the OS preference inside SVG documents.
(() => {
  const root = document.documentElement;
  const system = window.matchMedia('(prefers-color-scheme: dark)');
  const objects = [...document.querySelectorAll('object[data-graphviz-theme]')];
  const images = [...document.querySelectorAll('img[data-graphviz-theme]')];

  function mode() {
    const scheme = getComputedStyle(root).colorScheme;
    if (scheme === 'light' || scheme === 'dark') return scheme;
    return system.matches ? 'dark' : 'light';
  }

  function updateObject(object) {
    const svg = object.contentDocument?.documentElement;
    if (svg) svg.style.colorScheme = `only ${mode()}`;
  }

  function update() {
    for (const object of objects) updateObject(object);
    for (const image of images) {
      image.dataset.graphvizSource ||= image.getAttribute('src');
      const src = image.dataset.graphvizSource.replace(/\.svg(?=$|[?#])/, `-${mode()}.svg`);
      if (image.getAttribute('src') !== src) image.setAttribute('src', src);
    }
  }

  for (const object of objects) {
    object.addEventListener('load', () => updateObject(object));
  }
  new MutationObserver(update).observe(root, {
    attributes: true, attributeFilter: ['class', 'style'],
  });
  system.addEventListener('change', update);
  update();
})();
