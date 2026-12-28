// Replays saved cross-examinations (data.js). When the page is served by "python -m jirah.app", it also takes new pages.
const D = window.JIRAH, $ = id => document.getElementById(id), calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c])), pause = ms => new Promise(r => setTimeout(r, ms));
const pct = (x, d = 1) => (100 * x).toFixed(d) + '%', num = n => n.toLocaleString('en-IN');
const ICON = {
  accept: '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 8.6 6.6 12 13 4.4"/></svg>',
  review: '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M1.5 8S4 3.5 8 3.5 14.5 8 14.5 8 12 12.5 8 12.5 1.5 8 1.5 8Z"/><circle cx="8" cy="8" r="2" fill="currentColor" stroke="none"/></svg>',
  abstain: '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" aria-hidden="true"><path d="M3.5 8h9"/></svg>',
  bad: '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" aria-hidden="true"><path d="m4 4 8 8M12 4l-8 8"/></svg>',
  play: '<svg viewBox="0 0 12 12" fill="currentColor" aria-hidden="true"><path d="M2.5 1v10L11 6z"/></svg>'
};
ICON.person = ICON.accept;
const WORD = {accept: 'Accept', review: 'Review', abstain: 'Abstain', person: 'Checked'};
let now, open = null, bar = D.bar, run = 0;

// ---- the paper: as it came, and Jirah's clean copy of it ----
let view, moving, side = 'page';
const sheetOf = s => s === 'clean' ? now.clean : now, spotOf = (a, s = side) => s === 'clean' ? a.at : a.spot;
function look(box, covered = false, on = null, which = side) {
  if (which !== side) { side = which; drawPaper(); }
  const s = $('paper'), [W, H] = sheetOf(side).size, to = box ? [box[0], box[1], box[2] - box[0], box[3] - box[1]] : [0, 0, W, H], from = view || to, t0 = performance.now(), ms = calm || !view ? 0 : 520;
  s.classList.toggle('covered', covered); s.classList.toggle('dim', on !== null); s.querySelectorAll('.spot').forEach(r => r.classList.toggle('on', r.dataset.k === on)); cancelAnimationFrame(moving);
  const step = t => { const p = ms ? Math.min(1, (t - t0) / ms) : 1, e = 1 - (1 - p) ** 3; view = from.map((v, i) => v + (to[i] - v) * e); s.setAttribute('viewBox', view.join(' ')); if (p < 1) moving = requestAnimationFrame(step); };
  step(t0);
}
const pad = (b, p) => [b[0] - p, b[1] - p, b[2] - b[0] + 2 * p, b[3] - b[1] + 2 * p];
const rect = (b, cls, k) => { const [x, y, w, h] = pad(b, 4); return `<rect class="${cls}" data-k="${esc(k)}" x="${x}" y="${y}" width="${w}" height="${h}"/>`; };
const paint = () => now.paint.map(p => `<rect class="paint" x="${p[0]}" y="${p[1]}" width="${p[2] - p[0]}" height="${p[3] - p[1]}" fill="${p[4]}"/>`).join('');
const picture = s => { const {image, size} = sheetOf(s); return `<image href="${image}" width="${size[0]}" height="${size[1]}"/>`; };
function cut(box, covered = false, s = 'clean') {
  const w = box[2] - box[0], h = box[3] - box[1]; return `<svg class="cut${covered ? ' covered' : ''}" viewBox="${box[0]} ${box[1]} ${w} ${h}" style="aspect-ratio:${w}/${h};--r:${(w / h).toFixed(3)}" aria-hidden="true">${picture(s)}${covered ? paint() : ''}</svg>`;
}
function drawPaper() {
  view = null; $('paper').style.aspectRatio = now.size.join('/'); $('paper').innerHTML = picture(side) + (side === 'clean' ? paint() : '') + now.answers.filter(a => a.spot && a.value).map(a => rect(spotOf(a), 'spot ' + status(a), a.key)).join('');
  $('paper').querySelectorAll('.spot').forEach(r => r.onclick = () => toggle(r.dataset.k)); look(null);
  $('sides').hidden = !now.clean.done.length; $('sides').querySelectorAll('button').forEach(b => { b.setAttribute('aria-pressed', b.dataset.side === side); b.onclick = () => { run++; look(null, false, null, b.dataset.side); $('where').textContent = about(); }; });
}
const about = () => side === 'clean' ? `Jirah's clean copy: ${now.clean.done.join(', ')}.` : 'Green spots were accepted. Amber spots need a person.';

// ---- the form ----
const sure = a => Math.min(99, Math.round(100 * a.sure)) + '%';
const status = a => a.person !== undefined ? 'person' : a.veto || a.score < bar ? 'review' : a.value ? 'accept' : 'abstain';
const shown = a => a.person !== undefined ? a.person : a.value;
function story() {
  const n = {accept: 0, review: 0, abstain: 0, person: 0}; now.answers.forEach(a => n[status(a)]++); const say = [], miss = now.answers.filter(a => a.right === false), saved = now.answers.filter(a => a.first_right === false && a.right && status(a) === 'accept'), stopped = a => ['review', 'person'].includes(status(a)), caught = miss.filter(stopped), slipped = miss.length - caught.length;
  if (n.accept) say.push(`<b>${n.accept} can go straight into the form</b>`); if (n.review) say.push(`<b>${n.review} need${n.review === 1 ? 's' : ''} a person</b>`); if (n.abstain) say.push(`${n.abstain} ${n.abstain === 1 ? 'is' : 'are'} not on this paper`); if (n.person) say.push(`${n.person} checked by you`);
  let t = `Of ${now.answers.length} fields, ${say.join(', ').replace(/, ([^,]*)$/, ' and $1')}.`; const worst = caught.filter(a => a.value).sort((a, b) => b.sure - a.sure)[0];
  if (worst) t += worst.state === 'conflict' ? ` The paper gives two different values for the ${esc(worst.ask)}. Jirah noticed.` : ` Patram got the ${esc(worst.ask)} wrong${worst.sure >= .5 ? ` and was ${sure(worst)} sure of it` : ''}. Jirah stopped it.`;
  const turned = now.answers.filter(a => a.first && a.first_right === false && a.right && stopped(a)).sort((a, b) => b.sure - a.sure)[0];
  if (!worst && turned) t += ` At first Patram got the ${esc(turned.ask)} wrong${turned.sure >= .5 ? ` and was ${sure(turned)} sure of it` : ''}. Jirah noticed, so a person sees both readings.`;
  if (saved.length) t += ` At first Patram misread the ${saved.map(a => esc(a.ask)).join(' and the ')}. A second look at a clean copy put ${saved.length > 1 ? 'them' : 'it'} right.`; if (slipped) t += ` ${slipped} wrong answer${slipped > 1 ? 's' : ''} still got through.`; $('story').innerHTML = t;
}
function why(a) {
  const s = status(a); if (s === 'person') return 'A person has checked this one.'; if (s === 'accept') return 'It held up. This value can go into the form.'; if (s === 'abstain') return 'Patram finds no such value, however it is asked. The field stays empty.';
  const full = t => /^(this|the|another|there)\b/.test(t) ? t : `Patram ${t}`; return a.against.length ? `Not safe to use: ${a.against.slice(0, 2).map(full).join(', and ')}.` : 'It passed the tests, but not clearly enough for this bar.';
}
function sheet(a) {
  const s = status(a), list = a.tests.map((t, i) => `<li data-i="${i}" tabindex="0"><div><h3>${esc(t.name)}</h3><p class="q">${esc(t.asked)}</p>${t.crop ? cut(t.crop, t.covered) : ''}<p class="a${/^(Not on|Cannot|Points|No answer|I don't)/.test(t.said) ? ' none' : ''}">${esc(t.said)}</p></div><span class="res ${t.ok ? 'good' : 'bad'}" role="img" aria-label="${t.ok ? 'Passed' : 'Failed'}">${t.ok ? ICON.accept : ICON.bad}</span></li>`).join('');
  const pick = s === 'review' || s === 'person' ? `<div class="pick"><p>${a.spot ? 'What does the paper say here?' : 'What does the paper say?'}</p>${a.spot ? `${now.clean.done.length ? `<small>As it came</small>${cut(wide(a.spot, 'page'), false, 'page')}<small>Clean copy</small>` : ''}${cut(wide(a.at, 'clean'))}` : ''}<div>${a.readings.map(r => `<button data-v="${esc(r)}" aria-pressed="${a.person === r}">${esc(r)}</button>`).join('')}<button class="plain" data-v="" aria-pressed="${a.person === ''}">Leave it empty</button></div></div>` : '';
  const truth = a.right === undefined ? '' : `<p class="truth">${a.state === 'conflict' ? 'The paper contradicts itself here, so only a person can decide.' : a.state === 'unreadable' ? `This spot was smudged on purpose. Before that it said <b>${esc(a.truth)}</b>.` : a.state === 'absent' ? 'The paper really has no such value.' : `The right answer is <b>${esc(a.truth)}</b>.`} Patram alone was ${sure(a)} sure of ${a.first === a.value ? `its own answer${a.first_right ? '' : ', which is wrong'}` : `another answer: ${a.first ? `<b>${esc(a.first)}</b>` : 'that it is not on the page'}`}.</p>`;
  return `<div class="sheet"><div class="verdict"><p>${esc(why(a))}</p><button class="play">${ICON.play}Replay the questioning</button></div>${pick}<ol class="tests">${list}</ol>${truth}</div>`;
}
const wide = (b, s) => { const h = b[3] - b[1], w = b[2] - b[0], x = Math.max(h * 1.2, w * .15); return [Math.max(0, b[0] - x), Math.max(0, b[1] - h * .45), Math.min(sheetOf(s).size[0], b[2] + x), Math.min(sheetOf(s).size[1], b[3] + h * .45)]; };
function drawForm() {
  $('formname').textContent = now.title; $('fields').innerHTML = now.answers.map(a => { const s = status(a), v = shown(a); return `<li data-k="${esc(a.key)}"><button class="row" aria-expanded="${open === a.key}"><span class="ask">${esc(a.ask)}</span><span class="chip ${s}">${ICON[s]}${WORD[s]}</span><span class="val${v ? '' : ' empty'}">${v ? esc(v) : 'Not on the page'}</span></button>${open === a.key ? sheet(a) : ''}</li>`; }).join('');
  $('fields').querySelectorAll('li[data-k]').forEach(li => {
    const a = now.answers.find(x => x.key === li.dataset.k); li.querySelector('.row').onclick = () => toggle(a.key); const box = li.querySelector('.sheet'); if (!box) return;
    box.querySelector('.play').onclick = () => replay(a, box); box.querySelectorAll('.pick button').forEach(b => b.onclick = () => { a.person = b.dataset.v; draw(); });
    box.querySelectorAll('.tests li').forEach(l => { const go = () => { run++; focus(a, a.tests[l.dataset.i], l); }; l.onclick = go; l.onfocus = go; });
  });
}
function focus(a, t, li) { li.parentNode.querySelectorAll('.now').forEach(x => x.classList.remove('now')); li.classList.add('now'); const near = a.tests.find(x => x.name === 'Shown the neighbourhood'), spot = t.name === 'Shown only the spot'; look(spot ? (near || {}).crop || wide(t.crop, 'clean') : t.crop || null, !!t.covered, a.spot ? a.key : null, t.crop || t.clean ? 'clean' : 'page'); $('where').textContent = `${t.name}: ${t.asked}`; }
async function replay(a, box) {
  const me = ++run, all = [...box.querySelectorAll('.tests li')]; all.forEach(l => l.classList.add('wait'));
  for (const [i, l] of all.entries()) { if (me !== run) return all.forEach(x => x.classList.remove('wait')); l.classList.remove('wait'); focus(a, a.tests[i], l); l.scrollIntoView({block: 'nearest', behavior: calm ? 'auto' : 'smooth'}); await pause(a.tests[i].crop ? 1700 : 1150); }
  if (me === run) { all.forEach(l => l.classList.remove('now')); look(null, false, a.spot ? a.key : null, 'page'); $('where').textContent = why(a); }
}
function toggle(k) { run++; open = open === k ? null : k; side = 'page'; draw(); const a = now.answers.find(x => x.key === open); look(null, false, a && a.spot ? a.key : null, 'page'); if (a) $('fields').querySelector(`[data-k="${CSS.escape(k)}"]`).scrollIntoView({block: 'nearest', behavior: calm ? 'auto' : 'smooth'}); }
function draw() { drawPaper(); drawForm(); story(); $('where').textContent = about(); }
function show(c) { now = c; open = null; side = 'page'; run++; draw(); $('picker').querySelectorAll('button').forEach(b => b.setAttribute('aria-selected', b.dataset.id === c.id)); }

function drawPicker(live) {
  $('picker').innerHTML = (live ? '<button role="tab" data-id="own"><i>+</i><span><b>Your own page</b>JPG, PNG or PDF</span></button>' : '') + D.cases.map(c => `<button role="tab" data-id="${esc(c.id)}"><img src="${c.image}" alt="" loading="lazy"><span><b>${esc(c.title)}</b>${esc(c.paper)}</span></button>`).join('');
  $('picker').querySelectorAll('button').forEach(b => b.onclick = () => { const own = b.dataset.id === 'own'; $('own').hidden = !own; if (own) $('file').focus(); else show(D.cases.find(c => c.id === b.dataset.id)); });
}

// ---- how careful ----
const R = D.results, NAMES = {'Jirah': ['Jirah', 'var(--blue)'], 'Token probability': ['Token probability', 'var(--orange)'], 'Asked in two ways': ['Asked in two ways', 'var(--aqua)'], 'Patram, told to say "I don\'t know"': ['Patram, told to say “I don’t know”', 'var(--yellow)']};
const DOTS = Object.keys(NAMES).slice(3), CURVES = {...R.curves}; for (const m of R.methods) if (DOTS.includes(m.method)) CURVES[m.method] ??= [[m.automatic, m.error]]; const ORDER = Object.keys(NAMES).filter(k => CURVES[k]);
const at = b => { let best = null; for (const p of R.steps) if (p.bar >= b) best = p; return best || {bar: 1, share: 0, error: 0, n: 0, wrong: 0}; };
function drawCount() {
  const p = at(bar); $('count').innerHTML = `<div><dt>of ${num(R.questions)} test answers need no person</dt><dd>${pct(p.share, 0)}</dd></div><div><dt>of those are wrong (${pct(p.error, 2)})</dt><dd>${num(p.wrong)}</dd></div><div><dt>answers go to a person</dt><dd>${num(R.questions - p.n)}</dd></div><div><dt>wrong answers from Patram alone</dt><dd>${num(R.patram_wrong)}</dd></div>`;
  const m = $('plot').querySelector('.here'); if (m) m.setAttribute('transform', `translate(${X(p.share)},${Y(Math.min(p.error, TOP))})`);
}
const BW = 720, BH = 360, L = 52, B = 44, T = 14, RT = 18, TOP = Math.max(.02, Math.min(.12, Math.ceil(100 * R.patram_wrong / R.questions * 1.1) / 100)), X = x => L + x * (BW - L - RT), Y = y => BH - B - y / TOP * (BH - B - T);
function drawChart() {
  const step = TOP > .06 ? .02 : TOP > .03 ? .01 : .005, ys = []; for (let y = 0; y <= TOP + 1e-9; y += step) ys.push(y);
  const line = pts => pts.filter(p => p[1] <= TOP).map((p, i) => `${i ? 'L' : 'M'}${X(p[0]).toFixed(1)},${Y(p[1]).toFixed(1)}`).join('');
  $('legend').innerHTML = ORDER.map(k => `<span><i class="${DOTS.includes(k) ? 'dot' : ''}" style="${DOTS.includes(k) ? 'background' : 'border-color'}:${NAMES[k][1]}"></i>${NAMES[k][0]}</span>`).join('') + `<span><i class="dash"></i>Our promise: at most ${pct(R.risk, 0)} wrong</span>`;
  $('plot').innerHTML = `<svg viewBox="0 0 ${BW} ${BH}" role="img" aria-label="Share of wrong answers against the share of answers that need no person">${ys.map(y => `<line x1="${L}" x2="${BW - RT}" y1="${Y(y)}" y2="${Y(y)}" stroke="#e1e6df"/><text x="${L - 8}" y="${Y(y) + 4}" text-anchor="end">${pct(y, step < .01 ? 1 : 0)}</text>`).join('')}${[0, .2, .4, .6, .8, 1].map(x => `<text x="${X(x)}" y="${BH - B + 20}" text-anchor="middle">${pct(x, 0)}</text>`).join('')}<text x="${X(.5)}" y="${BH - 4}" text-anchor="middle">Answers that need no person</text>
    <line x1="${L}" x2="${BW - RT}" y1="${Y(R.risk)}" y2="${Y(R.risk)}" stroke="#4d5872" stroke-width="1.5" stroke-dasharray="6 4"/>
    ${ORDER.map(k => [k, CURVES[k]]).reverse().map(([k, c]) => DOTS.includes(k) ? `<circle cx="${X(c[0][0])}" cy="${Y(Math.min(TOP, c[0][1]))}" r="5" fill="${NAMES[k][1]}" stroke="#fff" stroke-width="2"/>` : `<path d="${line(c)}" fill="none" stroke="${NAMES[k][1]}" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/>`).join('')}
    <line class="cross" y1="${T}" y2="${BH - B}" stroke="#4d5872" visibility="hidden"/><circle class="here" r="6" fill="var(--blue)" stroke="#fff" stroke-width="2"/></svg><div class="tip" hidden></div>`;
  const svg = $('plot').querySelector('svg'), tip = $('plot').querySelector('.tip'), cross = svg.querySelector('.cross'), near = (c, x) => c.reduce((a, b) => Math.abs(b[0] - x) < Math.abs(a[0] - x) ? b : a);
  svg.onpointermove = e => { const r = svg.getBoundingClientRect(), x = Math.min(1, Math.max(0, ((e.clientX - r.left) / r.width * BW - L) / (BW - L - RT))); cross.setAttribute('x1', X(x)); cross.setAttribute('x2', X(x)); cross.setAttribute('visibility', 'visible'); tip.hidden = false; tip.innerHTML = `<b>${pct(x, 0)} need no person</b>` + ORDER.filter(k => !DOTS.includes(k)).map(k => [k, CURVES[k]]).map(([k, c]) => `<br>${NAMES[k][0]}: ${pct(near(c, x)[1], 2)} wrong`).join(''); tip.style.left = Math.min(r.width - tip.offsetWidth, Math.max(0, X(x) / BW * r.width - tip.offsetWidth / 2)) + 'px'; tip.style.top = '4px'; };
  svg.onpointerleave = () => { tip.hidden = true; cross.setAttribute('visibility', 'hidden'); };
  $('chartsub').textContent = `${num(R.questions)} test answers from ${num(R.pages)} pages that were never used for tuning`;
  $('table').innerHTML = `<table><tr><th>Method</th><th class="n">Need no person</th><th class="n">Wrong among them</th><th class="n">Share wrong</th></tr>${R.methods.map(m => `<tr><td>${esc(m.method)}</td><td class="n">${pct(m.automatic)}</td><td class="n">${m.wrong}</td><td class="n">${pct(m.error, 2)}</td></tr>`).join('')}</table>`;
}
function setBar(b) { bar = b; const p = R.steps.findIndex(s => s.bar <= b); $('bar').value = 1000 - 1000 * (p < 0 ? R.steps.length - 1 : p) / (R.steps.length - 1); drawCount(); if (now) { const a = open; draw(); open = a; } }
function drawFails() {
  $('failsub').textContent = R.wrong.length ? `These ${R.wrong.length} wrong answers got past Jirah on the test pages. Every other mistake was sent to a person.` : 'No wrong answer got past Jirah on the test pages.';
  const spot = w => w.spot ? `<img src="${esc(w.spot)}" alt="The spot on the paper" loading="lazy">` : '<small>no picture kept</small>', pics = R.wrong.some(w => w.spot);
  $('failtable').innerHTML = R.wrong.length ? `<tr><th>Page</th><th>Field</th>${pics ? '<th>The spot</th>' : ''}<th>Patram said</th><th>Truth</th></tr>` + R.wrong.map(w => `<tr><td>${esc(w.name)}</td><td>${esc(w.ask)}</td>${pics ? `<td>${spot(w)}</td>` : ''}<td class="v">${esc(w.said || 'not on the page')}</td><td class="v">${esc(w.truth)}</td></tr>`).join('') : '';
}

// ---- new pages, only when a model is running behind this page ----
async function live() {
  let ok = false; if (location.protocol !== 'file:') try { ok = (await (await fetch('api/ready')).json()).ready; } catch { /* a plain web page: only the saved papers */ }
  drawPicker(ok); show(D.cases[0]); if (!ok) return;
  const read = f => new Promise(r => { const x = new FileReader(); x.onload = () => r(x.result); x.readAsDataURL(f); }), post = async (to, body) => { const c = await (await fetch(to, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)})).json(); if (c.error) throw Error(c.error); return c; };
  const go = $('own').querySelector('.go'), names = $('names'), tell = t => { $('busy').textContent = t; }; let offered = '';
  $('file').onchange = async () => {
    const f = $('file').files[0]; if (!f || (names.value.trim() && names.value !== offered)) return; tell('Patram is looking for the fields on this page…');
    try { const {fields} = await post('api/fields', {image: await read(f)}); if (f === $('file').files[0] && (!names.value.trim() || names.value === offered)) names.value = offered = fields.join('\n'); tell(fields.length ? 'These are the fields Patram found. Change the list as you like.' : 'Patram found no fields. Type the ones you need.'); } catch (err) { tell(`Type the fields you need. (${err.message})`); }
  };
  $('own').onsubmit = async e => {
    e.preventDefault(); const f = $('file').files[0], t0 = Date.now(), tick = setInterval(async () => { try { tell(`${(await (await fetch('api/step')).json()).step} (${Math.round((Date.now() - t0) / 1000)} s)`); } catch { /* asked again in a second */ } }, 1000); go.disabled = true; tell('Reading the page…');
    try { const c = await post('api/examine', {image: await read(f), fields: names.value.split('\n').map(s => s.trim()).filter(Boolean)}); c.title = f.name; show(c); tell(`Done in ${Math.round(c.seconds)} seconds.`); } catch (err) { tell(`That did not work: ${err.message}`); } finally { clearInterval(tick); go.disabled = false; }
  };
}
$('bar').oninput = e => setBar(R.steps[Math.round((1000 - e.target.value) / 1000 * (R.steps.length - 1))].bar); $('reset').onclick = () => setBar(D.bar);
drawChart(); drawFails(); live().then(() => setBar(D.bar));
