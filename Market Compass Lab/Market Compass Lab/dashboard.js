const $ = id => document.getElementById(id);
const frames = ['1m', '5m', '15m', '1h'];
const frameNames = {'1m': '1 minute', '5m': '5 minutes', '15m': '15 minutes', '1h': '1 hour'};
const pageNames = {overview: 'Market overview', trend: 'Market trend', options: 'Option chain',
  backtest: 'Backtest', journal: 'Signal journal'};
const fmt = value => value == null ? '—' : new Intl.NumberFormat('en-IN', {maximumFractionDigits: 2}).format(value);
let page = 'overview', latest = null, hover = -1, chartGeometry = null, loadNumber = 0, noticeTimer;

function query() {
  return new URLSearchParams({symbol: $('symbol').value, frame: $('frame').value, source: $('source').value}).toString();
}

async function request(path, options) {
  const response = await fetch(path, options);
  const body = await response.json();
  if (!response.ok) throw new Error(body.error || 'The request could not be completed.');
  return body;
}

function notice(message, error = false) {
  clearTimeout(noticeTimer);
  const box = $('notice');
  box.textContent = message;
  box.classList.toggle('error', error);
  box.hidden = false;
  noticeTimer = setTimeout(() => { box.hidden = true; }, 6000);
}

function tableRows(target, rows, keys) {
  const body = $(target);
  body.replaceChildren();
  if (!rows.length) {
    const cell = document.createElement('td');
    cell.colSpan = keys.length;
    cell.textContent = 'No records available.';
    const tr = document.createElement('tr');
    tr.append(cell);
    body.append(tr);
    return;
  }
  for (const row of rows) {
    const tr = document.createElement('tr');
    for (const key of keys) {
      const td = document.createElement('td');
      const value = row[key];
      td.textContent = typeof value === 'number' ? fmt(value) : value == null ? '—' : value;
      tr.append(td);
    }
    body.append(tr);
  }
}

function frameCards(target, scores) {
  const container = $(target);
  container.replaceChildren();
  for (const frame of frames) {
    const score = scores[frame];
    const button = document.createElement('button');
    button.className = 'frame-card' + ($('frame').value === frame ? ' selected' : '');
    const label = document.createElement('small');
    label.textContent = frameNames[frame];
    const direction = document.createElement('strong');
    direction.textContent = score.ready ? score.direction : 'Pending';
    const bar = document.createElement('div');
    bar.className = 'bar';
    for (const side of ['bull', 'bear']) {
      const segment = document.createElement('span');
      segment.className = side;
      segment.style.width = (score[side] || 0) + '%';
      bar.append(segment);
    }
    const detail = document.createElement('small');
    detail.textContent = score.ready ? 'Bull ' + score.bull + ' · Bear ' + score.bear : 'Needs 21 candles';
    button.append(label, direction, bar, detail);
    button.addEventListener('click', () => { $('frame').value = frame; refresh(); });
    container.append(button);
  }
}

function drawChart() {
  const canvas = $('chart');
  const rows = latest ? latest.candles : [];
  const width = canvas.clientWidth, height = canvas.clientHeight;
  if (!width || !height) return;
  const ratio = window.devicePixelRatio || 1;
  canvas.width = Math.round(width * ratio);
  canvas.height = Math.round(height * ratio);
  const ctx = canvas.getContext('2d');
  ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
  ctx.clearRect(0, 0, width, height);
  if (!rows.length) {
    ctx.fillStyle = '#62738a';
    ctx.font = '13px Segoe UI, sans-serif';
    ctx.fillText('No completed candles available', 15, 30);
    chartGeometry = null;
    return;
  }
  const left = 10, right = Math.min(76, width * 0.22), top = 16, bottom = 27;
  const plotW = Math.max(1, width - left - right), plotH = Math.max(1, height - top - bottom);
  let min = Math.min(...rows.map(r => r.low), ...rows.map(r => r.ema9), ...rows.map(r => r.ema20));
  let max = Math.max(...rows.map(r => r.high), ...rows.map(r => r.ema9), ...rows.map(r => r.ema20));
  const pad = (max - min || 1) * 0.06;
  min -= pad; max += pad;
  const step = plotW / rows.length;
  const x = i => left + (i + 0.5) * step;
  const y = price => top + (max - price) / (max - min) * plotH;
  chartGeometry = {left, step, count: rows.length};
  ctx.font = '11px Segoe UI, sans-serif';
  ctx.lineWidth = 1;
  for (let i = 0; i <= 5; i++) {
    const yy = top + plotH * i / 5;
    ctx.strokeStyle = '#e5ebf1';
    ctx.beginPath(); ctx.moveTo(left, yy); ctx.lineTo(left + plotW, yy); ctx.stroke();
    ctx.fillStyle = '#62738a';
    ctx.fillText(fmt(max - (max - min) * i / 5), left + plotW + 6, yy + 4);
  }
  rows.forEach((r, i) => {
    const color = r.close >= r.open ? '#087c78' : '#b44958';
    ctx.strokeStyle = color; ctx.fillStyle = color;
    ctx.beginPath(); ctx.moveTo(x(i), y(r.high)); ctx.lineTo(x(i), y(r.low)); ctx.stroke();
    const bodyWidth = Math.max(1, Math.min(9, step * 0.66));
    ctx.fillRect(x(i) - bodyWidth / 2, Math.min(y(r.open), y(r.close)), bodyWidth,
      Math.max(1, Math.abs(y(r.open) - y(r.close))));
  });
  for (const pair of [['ema9', '#087c78'], ['ema20', '#4b6ec7']]) {
    ctx.strokeStyle = pair[1]; ctx.lineWidth = 1.8; ctx.beginPath();
    rows.forEach((r, i) => { if (i === 0) ctx.moveTo(x(i), y(r[pair[0]])); else ctx.lineTo(x(i), y(r[pair[0]])); });
    ctx.stroke();
  }
  const every = Math.max(1, Math.ceil(rows.length / Math.max(2, Math.floor(plotW / 110))));
  ctx.fillStyle = '#62738a';
  for (let i = 0; i < rows.length; i += every) {
    const label = rows[i].time.replace('T', ' ').slice(5);
    ctx.fillText(label, Math.max(left, Math.min(x(i) - 20, left + plotW - 65)), height - 6);
  }
  if (hover >= 0 && hover < rows.length) {
    ctx.strokeStyle = '#62738a'; ctx.lineWidth = 1; ctx.setLineDash([4, 4]);
    ctx.beginPath(); ctx.moveTo(x(hover), top); ctx.lineTo(x(hover), top + plotH); ctx.stroke();
    ctx.setLineDash([]);
  }
}

function render(data) {
  latest = data;
  $('lastPrice').textContent = fmt(data.last);
  $('lastTime').textContent = data.updated ? data.updated.replace('T', ' ') + ' IST' : 'No completed candles';
  $('direction').textContent = data.selected.ready ? data.selected.direction : 'Pending';
  $('average').textContent = data.average ? data.average.bull + ' / 100' : '—';
  $('chartTitle').textContent = data.symbol + ' candles';
  $('sourcePill').classList.toggle('local', data.source === 'local');
  $('sourcePill').replaceChildren();
  const dot = document.createElement('i');
  $('sourcePill').append(dot, document.createTextNode(data.source === 'demo' ? ' Simulated data' : ' Local CSV'));
  $('source').querySelector('[value="local"]').disabled = !data.has_local;
  frameCards('frameCards', data.scores);
  frameCards('trendCards', data.scores);
  $('ruleTitle').textContent = frameNames[data.frame] + ' rules';
  tableRows('ruleRows', data.selected.rules, ['name', 'weight', 'bull', 'bear']);
  drawChart();
}

async function loadExtra() {
  if (page === 'options') {
    const data = await request('/api/chain?' + query());
    $('chainInfo').textContent = data.time ? 'Snapshot ' + data.time.replace('T', ' ') + ' IST · Expiry ' + data.expiry : 'Import an options CSV to view a local snapshot.';
    tableRows('chainRows', data.rows, ['strike', 'side', 'ltp', 'bid', 'ask', 'volume', 'open_interest']);
  } else if (page === 'backtest') {
    const data = await request('/api/backtest?' + query());
    const metrics = $('backtestMetrics');
    metrics.replaceChildren();
    for (const item of [['Trades', data.count], ['Net points', data.points], ['Win rate', data.win_rate + '%']]) {
      const card = document.createElement('article');
      card.className = 'metric';
      const label = document.createElement('span'), value = document.createElement('strong');
      label.textContent = item[0]; value.textContent = item[1];
      card.append(label, value); metrics.append(card);
    }
    tableRows('tradeRows', data.trades, ['time', 'side', 'entry', 'exit', 'reason', 'points']);
  } else if (page === 'journal') {
    tableRows('journalRows', await request('/api/journal'), ['bar_time', 'symbol', 'frame', 'source', 'direction', 'bull', 'bear', 'price']);
  }
}

async function refresh(includeExtra = true) {
  const sequence = ++loadNumber;
  try {
    const data = await request('/api/dashboard?' + query());
    if (sequence !== loadNumber) return;
    render(data);
    if (includeExtra) await loadExtra();
  } catch (error) { notice(error.message, true); }
}

function navigate(next) {
  page = next;
  $('pageTitle').textContent = pageNames[next];
  document.querySelectorAll('.page').forEach(el => { el.hidden = el.id !== next; });
  document.querySelectorAll('.nav').forEach(el => {
    el.classList.toggle('active', el.dataset.page === next);
    if (el.dataset.page === next) el.setAttribute('aria-current', 'page');
    else el.removeAttribute('aria-current');
  });
  refresh();
}

document.querySelectorAll('.nav').forEach(el => el.addEventListener('click', () => navigate(el.dataset.page)));
for (const id of ['symbol', 'frame', 'source']) $(id).addEventListener('change', () => { hover = -1; refresh(); });
$('runBacktest').addEventListener('click', () => refresh());
$('saveSignal').addEventListener('click', async () => {
  try {
    const result = await request('/api/journal?' + query(), {method: 'POST'});
    notice(result.saved ? 'Snapshot saved to the journal.' : 'This candle is already in the journal.');
  } catch (error) { notice(error.message, true); }
});
$('openData').addEventListener('click', () => { $('importMessage').textContent = ''; $('dataDialog').showModal(); });
$('closeData').addEventListener('click', () => $('dataDialog').close());
async function importFile(kind, input) {
  const file = $(input).files[0];
  if (!file) { $('importMessage').textContent = 'Choose a CSV file first.'; return; }
  try {
    const result = await request('/api/import?kind=' + kind, {method: 'POST', body: await file.text()});
    $('importMessage').textContent = 'Imported ' + fmt(result.rows) + ' rows.';
    if (kind === 'market') {
      $('source').querySelector('[value="local"]').disabled = false;
      $('source').value = 'local';
    }
    await refresh();
  } catch (error) { $('importMessage').textContent = error.message; }
}
$('importMarket').addEventListener('click', () => importFile('market', 'marketFile'));
$('importOptions').addEventListener('click', () => importFile('options', 'optionsFile'));
$('chart').addEventListener('pointermove', event => {
  if (!chartGeometry || !latest) return;
  const x = event.clientX - $('chart').getBoundingClientRect().left;
  hover = Math.max(0, Math.min(chartGeometry.count - 1, Math.floor((x - chartGeometry.left) / chartGeometry.step)));
  const bar = latest.candles[hover];
  $('chartCaption').textContent = bar.time.replace('T', ' ') + '  O ' + fmt(bar.open) + '  H ' + fmt(bar.high) +
    '  L ' + fmt(bar.low) + '  C ' + fmt(bar.close);
  drawChart();
});
$('chart').addEventListener('pointerleave', () => {
  hover = -1; $('chartCaption').textContent = 'Move over the chart for candle details.'; drawChart();
});
window.addEventListener('resize', drawChart);
refresh();
setInterval(() => { if (document.visibilityState === 'visible') refresh(page === 'options'); }, 15000);
