// CI only: inspect a disposable Electron app through its local debugging port.
'use strict';
const delay = ms => new Promise(resolve => setTimeout(resolve, ms));

async function main() {
  const base = process.argv[2];
  if (!/^http:\/\/127\.0\.0\.1:\d+$/.test(base)) throw new Error('Loopback debugging URL required');
  const deadline = Date.now() + 90000;
  let target;
  while (Date.now() < deadline) {
    try {
      target = (await (await fetch(base + '/json/list')).json()).find(t => t.type === 'page' && t.webSocketDebuggerUrl);
      if (target) break;
    } catch {}
    await delay(300);
  }
  if (!target) throw new Error('T3 GUI did not expose a page');
  const ws = new WebSocket(target.webSocketDebuggerUrl);
  await new Promise((resolve, reject) => {
    ws.addEventListener('open', resolve, {once:true});
    ws.addEventListener('error', reject, {once:true});
  });
  let sequence = 0;
  const pending = new Map();
  ws.addEventListener('message', event => {
    const message = JSON.parse(event.data);
    const handlers = pending.get(message.id);
    if (!handlers) return;
    pending.delete(message.id);
    message.error ? handlers.reject(new Error(JSON.stringify(message.error))) : handlers.resolve(message.result);
  });
  function evaluate(expression) {
    return new Promise((resolve, reject) => {
      const id = ++sequence;
      pending.set(id, {resolve,reject});
      ws.send(JSON.stringify({id,method:'Runtime.evaluate',params:{expression,returnByValue:true}}));
    });
  }
  let text = '';
  try {
    while (Date.now() < deadline) {
      const result = await evaluate('document.body ? document.body.innerText : ""');
      text = result.result?.value || '';
      if (text.includes('Mac GUI answer')) {
        process.stdout.write(JSON.stringify({gui_rendered:true, imported_answer_visible:true}) + '\n');
        return;
      }
      await evaluate(`(() => {
        const title = 'Native Mac acceptance';
        const thread = [...document.querySelectorAll('li[data-thread-item]')]
          .find(el => el.textContent.includes(title));
        if (thread) {
          const row = thread.querySelector('[data-sidebar-row]');
          if (row) row.click();
          return;
        }
        const shelf = document.querySelector('[data-testid="sidebar-settled-shelf-toggle"]');
        if (shelf && shelf.getAttribute('aria-expanded') !== 'true' && !shelf.dataset.probeOpened) {
          shelf.dataset.probeOpened = 'true';
          shelf.click();
          return;
        }
        const candidates = [...document.querySelectorAll('a,button,[role="link"],[role="button"]')]
          .filter(el => el.textContent.includes(title) || el.getAttribute('title') === title)
          .sort((a,b) => a.textContent.length - b.textContent.length);
        if (candidates[0]) candidates[0].click();
      })()`);
      await delay(400);
    }
    throw new Error('Imported answer did not render in T3 GUI: ' + text.slice(0, 4000));
  } finally {
    ws.close();
  }
}

const timeout = setTimeout(() => { process.stderr.write('GUI probe timeout\n'); process.exit(1); }, 100000);
main().catch(error => { process.stderr.write(String(error) + '\n'); process.exitCode = 1; })
  .finally(() => clearTimeout(timeout));
