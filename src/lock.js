// Закрывает готовый сайт паролем: node src/lock.js dist/family-guest.html dist/index.html < файл-с-паролем
// Внутри: gzip, затем AES-256-GCM, ключ из пароля через PBKDF2-SHA256. Без пароля в файле нет ни имён, ни фото.
const fs = require('fs'), zlib = require('zlib'), crypto = require('crypto');
const [src, out] = process.argv.slice(2);
const password = fs.readFileSync(0, 'utf8').trim().normalize('NFC');
if (!src || !out || !password) throw Error('Нужны два пути и пароль на входе');
if (password.length < 16) console.warn('Короткий пароль: зашифрованный файл можно скачать и подобрать пароль перебором.');
const html = fs.readFileSync(src, 'utf8').replace('<html lang="ru">', '<html lang="ru" class="guest">'); // родным только просмотр
if (!html.includes('class="guest"')) throw Error('Не найден тег html');
const ROUNDS = 1000000, salt = crypto.randomBytes(16), iv = crypto.randomBytes(12);
const key = crypto.pbkdf2Sync(password, salt, ROUNDS, 32, 'sha256');
const c = crypto.createCipheriv('aes-256-gcm', key, iv);
const body = Buffer.concat([salt, iv, c.update(zlib.gzipSync(html)), c.final(), c.getAuthTag()]);
fs.writeFileSync(out, `<!DOCTYPE html>
<html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex,nofollow,noarchive"><meta name="referrer" content="no-referrer">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data: blob:; media-src data: blob:; font-src data:; form-action 'none'">
<title>Вход</title><style>
:root{color-scheme:light dark}body{margin:0;min-height:100vh;display:grid;place-items:center;font:17px/1.4 system-ui,sans-serif;background:light-dark(#f4f5f7,#0b0c0f);color:light-dark(#101216,#f2f3f5)}
form{width:min(320px,calc(100vw - 40px));display:grid;gap:12px}label{font-weight:600}input,button{font:inherit;padding:12px 14px;border-radius:8px;box-sizing:border-box;width:100%}
input{border:1px solid light-dark(#c3c8d0,#3a3f49);background:light-dark(#fff,#15171c);color:inherit}button{border:0;background:#1f5bff;color:#fff;font-weight:600;cursor:pointer}button:disabled{opacity:.6}p{margin:0;min-height:1.4em}
</style></head><body><form><label for="pw">Пароль</label><input id="pw" type="password" autocomplete="current-password" required autofocus><button>Открыть</button><p role="status"></p></form>
<script type="text/plain" id="box">${body.toString('base64')}</script>
<script>
document.querySelector('form').addEventListener('submit', async e => {
  e.preventDefault();
  const say = document.querySelector('p'), btn = document.querySelector('button'), input = document.querySelector('input');
  btn.disabled = true; say.textContent = 'Открываю…';
  try {
    const raw = Uint8Array.from(atob(document.getElementById('box').textContent), c => c.charCodeAt(0));
    const base = await crypto.subtle.importKey('raw', new TextEncoder().encode(input.value.trim().normalize('NFC')), 'PBKDF2', false, ['deriveKey']);
    const key = await crypto.subtle.deriveKey({ name: 'PBKDF2', hash: 'SHA-256', salt: raw.subarray(0, 16), iterations: ${ROUNDS} }, base, { name: 'AES-GCM', length: 256 }, false, ['decrypt']);
    const zip = await crypto.subtle.decrypt({ name: 'AES-GCM', iv: raw.subarray(16, 28) }, key, raw.subarray(28));
    const html = await new Response(new Blob([zip]).stream().pipeThrough(new DecompressionStream('gzip'))).text();
    document.open(); document.write(html); document.close();
  } catch (err) {
    btn.disabled = false; input.select();
    say.textContent = err.name === 'OperationError' ? 'Пароль не подошёл.' : 'Не удалось открыть. Обновите браузер и попробуйте ещё раз.';
  }
});
</script></body></html>
`);
