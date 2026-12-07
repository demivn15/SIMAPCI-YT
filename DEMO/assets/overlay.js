// Overlay inyectado con addInitScript en todas las páginas grabadas:
// - un cursor dibujado (el video de Playwright no muestra el mouse) y un resaltado en cada clic;
// - un rótulo inferior con lo que se está demostrando.
// El rótulo se guarda en sessionStorage para que sobreviva a una navegación completa.
(() => {
  if (window.__demoOverlayInstalled) return;
  window.__demoOverlayInstalled = true;

  const STYLE = `
    #demo-cursor { position: fixed; z-index: 2147483647; left: 0; top: 0; width: 26px; height: 26px;
      pointer-events: none; transform: translate(-3px, -2px); transition: transform 40ms linear; }
    #demo-cursor svg { filter: drop-shadow(0 2px 3px rgba(0,0,0,.35)); }
    .demo-click { position: fixed; z-index: 2147483646; width: 44px; height: 44px; margin: -22px 0 0 -22px;
      border-radius: 50%; border: 3px solid #1e5fae; background: rgba(78,161,255,.25); pointer-events: none;
      animation: demo-click 650ms ease-out forwards; }
    @keyframes demo-click { from { transform: scale(.3); opacity: 1; } to { transform: scale(1.6); opacity: 0; } }
    #demo-caption { position: fixed; z-index: 2147483645; left: 50%; bottom: 22px; transform: translateX(-50%);
      max-width: 1500px; padding: 12px 26px; border-radius: 10px; pointer-events: none;
      background: rgba(30,41,59,.88); color: #fff; border-left: 6px solid #4ea1ff;
      font: 600 24px/1.35 "Inter", "Segoe UI", system-ui, Arial, sans-serif; letter-spacing: .01em;
      box-shadow: 0 6px 24px rgba(15,23,42,.25); transition: opacity 200ms; }
    #demo-caption.demo-top { bottom: auto; top: 22px; }
    #demo-caption.demo-side { left: auto; right: 36px; bottom: 48px; transform: none; max-width: 500px; }
    #demo-caption:empty { opacity: 0; }
    /* Chromium solo emite cuadros al video cuando algo cambia en pantalla: sin esto, la última
       pausa de cada escena (con la página quieta) se pierde al cerrar la grabación. */
    #demo-ticker { position: fixed; z-index: 2147483644; right: 0; bottom: 0; width: 2px; height: 2px;
      pointer-events: none; background: #000; animation: demo-tick 200ms steps(2) infinite; }
    @keyframes demo-tick { from { opacity: .01; } to { opacity: .03; } }
  `;

  const install = () => {
    if (document.getElementById('demo-cursor')) return;
    const style = document.createElement('style');
    style.textContent = STYLE;
    document.head.appendChild(style);

    const cursor = document.createElement('div');
    cursor.id = 'demo-cursor';
    cursor.innerHTML =
      '<svg width="26" height="26" viewBox="0 0 24 24"><path d="M4 2 L4 20 L9 15 L12.5 22 L15.5 20.6 L12 13.8 L19 13.8 Z" ' +
      'fill="#fff" stroke="#0f172a" stroke-width="1.6" stroke-linejoin="round"/></svg>';
    const last = JSON.parse(sessionStorage.getItem('demo-cursor') || '[960,540]');
    cursor.style.transform = `translate(${last[0] - 3}px, ${last[1] - 2}px)`;
    document.body.appendChild(cursor);

    const caption = document.createElement('div');
    caption.id = 'demo-caption';
    caption.textContent = sessionStorage.getItem('demo-caption') || '';
    const position = sessionStorage.getItem('demo-caption-position');
    if (position) caption.classList.add(`demo-${position}`);
    document.body.appendChild(caption);

    const ticker = document.createElement('div');
    ticker.id = 'demo-ticker';
    document.body.appendChild(ticker);
  };

  document.addEventListener('mousemove', (event) => {
    const cursor = document.getElementById('demo-cursor');
    if (cursor) cursor.style.transform = `translate(${event.clientX - 3}px, ${event.clientY - 2}px)`;
    sessionStorage.setItem('demo-cursor', JSON.stringify([event.clientX, event.clientY]));
  }, true);

  document.addEventListener('mousedown', (event) => {
    const ring = document.createElement('div');
    ring.className = 'demo-click';
    ring.style.left = `${event.clientX}px`;
    ring.style.top = `${event.clientY}px`;
    document.body.appendChild(ring);
    setTimeout(() => ring.remove(), 700);
  }, true);

  // API para las escenas
  window.__demoCaption = (text, position) => {
    sessionStorage.setItem('demo-caption', text || '');
    sessionStorage.setItem('demo-caption-position', position || '');
    const caption = document.getElementById('demo-caption');
    if (!caption) return;
    caption.textContent = text || '';
    caption.classList.toggle('demo-top', position === 'top');
    caption.classList.toggle('demo-side', position === 'side');
  };

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', install);
  else install();
})();
