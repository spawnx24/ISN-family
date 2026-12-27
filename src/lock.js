// Закрывает готовый сайт паролем: node src/lock.js dist/family-guest.html dist/site < файл-с-паролем
// Внутри папки лёгкая страница входа и зашифрованные части: само древо и каждый снимок отдельно.
// Древо грузится после ввода пароля, снимки подтягиваются уже на открытой странице.
// Шифр AES-256-GCM, ключ из пароля через PBKDF2-SHA256. Без пароля в файлах нет ни имён, ни фото.
const fs = require('fs'), path = require('path'), zlib = require('zlib'), crypto = require('crypto');
const [src, out] = process.argv.slice(2);
const password = fs.readFileSync(0, 'utf8').trim().normalize('NFC');
if (!src || !out || !password) throw Error('Нужны файл сайта, папка для результата и пароль на входе');
if (password.length < 16) console.warn('Короткий пароль: зашифрованный файл можно скачать и подобрать пароль перебором.');
const ROUNDS = 1000000, salt = crypto.randomBytes(16);
const key = crypto.pbkdf2Sync(password, salt, ROUNDS, 32, 'sha256');
fs.rmSync(out, { recursive: true, force: true });
fs.mkdirSync(out, { recursive: true });
const put = data => {
  const iv = crypto.randomBytes(12), c = crypto.createCipheriv('aes-256-gcm', key, iv);
  const body = Buffer.concat([iv, c.update(data), c.final(), c.getAuthTag()]);
  const name = crypto.createHash('sha256').update(body).digest('hex').slice(0, 20) + '.bin';
  fs.writeFileSync(path.join(out, name), body);
  return name;
};
const files = [], seen = new Map();
let map = '';
let html = fs.readFileSync(src, 'utf8').replace('<html lang="ru">', '<html lang="ru" class="guest">'); // родным только просмотр
if (!html.includes('class="guest"')) throw Error('Не найден тег html');
// Правила загрузки берутся от страницы входа: они строже к чужим сайтам и разрешают грузить свои снимки
html = html.replace(/<meta http-equiv="Content-Security-Policy"[^>]*>/, '');
// Вместо снимка в странице остаётся метка «data:image/jpeg,m12», её заменит скрипт входа
html = html.replace(/data:((?:image|video)\/[\w+-]+);base64,([A-Za-z0-9+/=]{200,})/g, (_, type, b64) => {
  if (!seen.has(b64)) { seen.set(b64, files.length); files.push([put(Buffer.from(b64, 'base64')), type]); }
  return `data:${type},m${seen.get(b64)}`;
});
// Карта нужна только разделу «Места», поэтому грузится отдельно, сразу после древа
html = html.replace(/(<script type="application\/json" id="geo">)(.+?)(<\/script>)/s, (_, a, geo, b) => { map = put(zlib.gzipSync(geo, { level: 9 })); return a + b; });
const main = put(zlib.gzipSync(JSON.stringify({ html, files, map }), { level: 9 }));
fs.writeFileSync(path.join(out, 'site.json'), JSON.stringify({ salt: salt.toString('base64'), main }));
fs.writeFileSync(path.join(out, '.nojekyll'), '');
fs.writeFileSync(path.join(out, 'robots.txt'), 'User-agent: *\nDisallow: /\n');
fs.writeFileSync(path.join(out, 'index.html'), `<!DOCTYPE html>
<html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex,nofollow,noarchive"><meta name="referrer" content="no-referrer">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data: blob:; media-src data: blob:; font-src data:; connect-src 'self'; form-action 'none'">
<title>Вход</title><style>
:root{color-scheme:light dark;--bg:#f4f5f7;--fg:#101216;--in:#fff;--ln:#c3c8d0}@media(prefers-color-scheme:dark){:root{--bg:#0b0c0f;--fg:#f2f3f5;--in:#15171c;--ln:#3a3f49}}
body{margin:0;min-height:100vh;display:grid;place-items:center;font:17px/1.4 system-ui,sans-serif;background:var(--bg);color:var(--fg)}
form{width:min(320px,calc(100vw - 40px));display:grid;gap:12px}label{font-weight:600}.show{font-weight:400;display:flex;gap:8px;align-items:center}.show input{width:20px;height:20px;margin:0}
#pw,button{font:inherit;padding:12px 14px;border-radius:8px;box-sizing:border-box;width:100%}
#pw{border:1px solid var(--ln);background:var(--in);color:inherit}button{border:0;background:#1f5bff;color:#fff;font-weight:600;cursor:pointer}button:disabled{opacity:.6}p{margin:0;min-height:2.8em}
</style></head><body><form><label for="pw">Пароль</label><input id="pw" type="password" autocomplete="current-password" autocapitalize="off" autocorrect="off" spellcheck="false" required>
<label class="show"><input type="checkbox" id="eye">Показать пароль</label><button>Открыть</button><p role="status"></p><noscript>Чтобы открыть древо, включите JavaScript в браузере.</noscript></form>
<script>
(() => { // отдельная область имён, чтобы не пересечься со скриптом древа
const pause = ms => new Promise(r => setTimeout(r, ms));
const load = async (url, opt) => { // связь на телефоне рвётся: пробуем до пяти раз
  for (let i = 1; ; i++) {
    const stop = new AbortController(), timer = setTimeout(() => stop.abort(), 60000);
    try {
      const r = await fetch(url, { ...opt, signal: stop.signal });
      if (!r.ok) throw Error(r.status);
      return await r.arrayBuffer();
    } catch (err) { if (i == 5) throw Object.assign(Error('Нет связи'), { name: 'Net' }); } finally { clearTimeout(timer); }
    await pause(700 * i);
  }
};
const unzip = b => new Response(new Blob([b]).stream().pipeThrough(new DecompressionStream('gzip'))).text();
const start = async () => {
  const m = JSON.parse(new TextDecoder().decode(await load('site.json?' + Date.now(), { cache: 'no-store' })));
  return { salt: Uint8Array.from(atob(m.salt), c => c.charCodeAt(0)), body: await load(m.main) };
};
let ready = start(); ready.catch(() => {}); // качаем заранее, пока вводят пароль
document.getElementById('eye').onchange = e => { document.getElementById('pw').type = e.target.checked ? 'text' : 'password'; };
document.querySelector('form').addEventListener('submit', async e => {
  e.preventDefault();
  const say = document.querySelector('p'), btn = document.querySelector('button'), input = document.getElementById('pw');
  btn.disabled = true; say.textContent = 'Загружаю древо…';
  const slow = setTimeout(() => { say.textContent = 'Связь медленная, продолжаю загружать…'; }, 8000);
  try {
    const { salt, body } = await ready;
    clearTimeout(slow); say.textContent = 'Открываю…';
    const base = await crypto.subtle.importKey('raw', new TextEncoder().encode(input.value.trim().normalize('NFC')), 'PBKDF2', false, ['deriveKey']);
    const key = await crypto.subtle.deriveKey({ name: 'PBKDF2', hash: 'SHA-256', salt, iterations: ${ROUNDS} }, base, { name: 'AES-GCM', length: 256 }, false, ['decrypt']);
    const open = b => crypto.subtle.decrypt({ name: 'AES-GCM', iv: new Uint8Array(b, 0, 12) }, key, new Uint8Array(b, 12));
    const { html, files, map } = JSON.parse(await unzip(await open(body)));
    document.open(); document.write(html); document.close();
    if (map) load(map).then(open).then(unzip).then(t => { document.getElementById('geo').textContent = t; dispatchEvent(new Event('geo')); }, () => dispatchEvent(new Event('nogeo')));
    pictures(files, open);
  } catch (err) {
    clearTimeout(slow); btn.disabled = false;
    if (err.name === 'Net') { ready = start(); ready.catch(() => {}); }
    else input.select();
    say.textContent = err.name === 'OperationError' ? 'Пароль не подошёл. Проверьте большие буквы и знаки.' : err.name === 'Net' ? 'Нет связи с сайтом. Проверьте интернет и нажмите ещё раз.' : 'Не удалось открыть. Обновите браузер и попробуйте ещё раз.';
  }
});
// Подставляет расшифрованные снимки вместо меток, в том числе в то, что нарисуют позже
function pictures(files, open) {
  const urls = [], mark = /^data:[^,;]+,m(\\d+)$/, tags = 'img[src^="data:"],video[src^="data:"]';
  const fix = el => { const m = mark.exec(el.getAttribute('src') || ''); if (!m) return; if (urls[m[1]]) { el.style.visibility = ''; el.src = urls[m[1]]; } else { el.style.visibility = 'hidden'; want(+m[1]); } };
  const scan = n => { if (n.nodeType != 1) return; if (n.matches(tags)) fix(n); n.querySelectorAll(tags).forEach(fix); };
  const queue = files.map((_, i) => i);
  const want = i => { const k = queue.indexOf(i); if (k > 0) { queue.splice(k, 1); queue.unshift(i); } }; // видимое вперёд
  new MutationObserver(list => { for (const m of list) m.type == 'attributes' ? fix(m.target) : m.addedNodes.forEach(scan); })
    .observe(document.documentElement, { childList: true, subtree: true, attributes: true, attributeFilter: ['src'] });
  scan(document.documentElement);
  const work = async () => {
    while (queue.length) {
      const i = queue.shift(), [name, type] = files[i];
      try {
        urls[i] = URL.createObjectURL(new Blob([await open(await load(name))], { type }));
        document.querySelectorAll('[src="data:' + type + ',m' + i + '"]').forEach(fix);
      } catch (err) { console.warn('Снимок не загрузился', err.message); }
    }
  };
  for (let n = 0; n < 4; n++) work();
}
})();
</script></body></html>`);
