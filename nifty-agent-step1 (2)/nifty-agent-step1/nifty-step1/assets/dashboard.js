const el = id => document.getElementById(id);
const market = el('market');
const expiry = el('expiry');
const optionExpiry = el('option-expiry');
const blockExpiryDay = el('block-expiry-day');
const refreshButton = el('refresh');
let activeRequest = null;

const indexNames = { NIFTY: 'NIFTY 50', BANKNIFTY: 'BANK NIFTY', SENSEX: 'SENSEX' };

function connection(state, label) {
  el('status').className = 'pill ' + state;
  el('status-label').textContent = label;
}

function renderScanner(data) {
  const score = data?.analysis ?? data?.reference_score;
  const signal = data?.action ?? 'WAIT';
  const reference = Boolean(data?.reference_score && !data.analysis);
  el('signal-contract').textContent = data?.future ?? '—';
  el('signal-ltp').textContent = formatPrice(data?.future_ltp);
  el('signal-volume').textContent = formatVolume(data?.future_volume);
  const summary = el('signal-summary');
  summary.className = 'signal-summary ' + (reference ? 'reference' : signal.toLowerCase());
  summary.querySelector('strong').textContent = reference ? 'REFERENCE · WAIT' : signal;
  summary.querySelector('small').textContent = [
    reference ? 'Prior session ' + score.date : '',
    data?.reason ?? 'Waiting for futures data',
  ].filter(Boolean).join(' · ');
  const scorePill = el('signal-score');
  scorePill.className = 'pill ' + (reference ? 'reference' : signal.toLowerCase());
  scorePill.textContent = score ? 'BUY ' + score.buy_pct + '% · SELL ' + score.sell_pct + '%' : 'Score pending';
  el('scanner-rules').replaceChildren(...(score?.breakdown ?? []).map(rule => {
    const li = document.createElement('li');
    const name = document.createElement('span');
    const points = document.createElement('strong');
    name.textContent = rule.indicator;
    points.className = rule.buy ? 'buy' : rule.sell ? 'sell' : 'muted';
    points.textContent = rule.buy ? 'BUY +' + rule.buy : rule.sell ? 'SELL +' + rule.sell : '0 points';
    li.append(name, points);
    return li;
  }));
}

function renderMarket(data) {
  const index = data?.market ?? market.value;
  el('spot-label').textContent = indexNames[index] ?? index;
  el('spot').textContent = data?.spot == null ? '—' : data.spot.toLocaleString('en-IN', {
    minimumFractionDigits: 2, maximumFractionDigits: 2,
  });
  const change = data?.spot_change_pct;
  const pill = el('spot-change');
  pill.textContent = change == null ? '' : (change > 0 ? '+' : '') + change.toFixed(2) + '%';
  pill.className = 'pill ' + (change > 0 ? 'good' : change < 0 ? 'bad' : 'neutral');
  el('chart-name').textContent = index + ' Futures';
  window.futuresChart.show(data);
  renderScanner(data);
}

function setTheme(theme) {
  document.documentElement.dataset.theme = theme;
  el('theme').textContent = theme === 'dark' ? '☾' : '☼';
  el('theme').setAttribute('aria-label', theme === 'dark' ? 'Switch to light theme' : 'Switch to dark theme');
  window.futuresChart.redraw();
}

try { setTheme(localStorage.getItem('nifty-theme') === 'dark' ? 'dark' : 'light'); } catch { setTheme('light'); }
el('theme').addEventListener('click', () => {
  const theme = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
  setTheme(theme);
  try { localStorage.setItem('nifty-theme', theme); } catch {}
});
function updateView() {
  const hash = window.location.hash;
  const navLinks = [...document.querySelectorAll('.sidebar nav a')];
  const section = navLinks.some(link => link.hash === hash) ? hash : '#dashboard';
  const optionView = section === '#chain';
  const futuresView = section === '#scanner';
  const changed = el('market-board').hidden !== optionView || el('charts').hidden !== futuresView;
  document.body.classList.toggle('option-view', optionView);
  document.body.classList.toggle('futures-signal-view', futuresView);
  document.title = optionView ? 'NIFTY PRO · Option Chain' :
    futuresView ? 'NIFTY PRO · Futures Signals' : 'NIFTY PRO · Dashboard';
  el('market-summary').hidden = optionView || futuresView;
  el('market-board').hidden = optionView;
  el('charts').hidden = futuresView;
  el('futures-expiry-control').hidden = optionView;
  el('chain').hidden = !optionView;
  el('option-expiry-control').hidden = !optionView;
  blockExpiryDay.disabled = market.value === 'NIFTY';
  blockExpiryDay.parentElement.hidden = blockExpiryDay.disabled || !optionView;
  for (const link of navLinks) {
    const active = link.hash === section;
    link.classList.toggle('active', active);
    if (active) link.setAttribute('aria-current', 'page');
    else link.removeAttribute('aria-current');
  }
  if (changed && section === '#charts') {
    el(section.slice(1)).scrollIntoView();
  } else if (changed) {
    window.scrollTo(0, 0);
  }
}

window.addEventListener('hashchange', event => {
  updateView();
  if ((new URL(event.oldURL).hash === '#chain') !== (window.location.hash === '#chain')) {
    refresh(true);
  }
});
updateView();


function clearSnapshot() {
  el('reason').textContent = '';
  el('option-reason').textContent = '';
  renderMarket(null);
  el('option-rows').replaceChildren();
}

function resetExpiry(select) {
  select.replaceChildren(new Option('Nearest available', ''));
  select.disabled = true;
}

function updateExpiry(select, dates, selected) {
  if (!dates.length) {
    resetExpiry(select);
    return;
  }
  const available = [...select.options].map(option => option.value);
  if (available.join(',') !== dates.join(',')) {
    select.replaceChildren(...dates.map(date => new Option(date, date)));
  }
  select.value = selected ?? '';
  select.disabled = false;
}

function makeRow(values) {
  const row = document.createElement('tr');
  values.forEach(value => {
    row.insertCell().textContent = value;
  });
  return row;
}

const formatPrice = value => value == null ? '—' : value.toFixed(2);
const formatVolume = value => value == null ? '—' : value.toLocaleString('en-IN');
const formatScore = value => value == null ? 'Pending' : value + '%';

const clock = new Intl.DateTimeFormat('en-IN', {
  timeZone: 'Asia/Kolkata', hour: '2-digit', minute: '2-digit', hour12: false,
});

function optionSignal(option, paper) {
  const { signal, score, direction_signal: directionSignal } = option;
  const reference = score?.source === 'prior';
  const cell = document.createElement('span');
  const badge = document.createElement('span');
  badge.className = 'badge ' + (reference ? 'reference' : directionSignal.toLowerCase());
  badge.textContent = reference ? 'REFERENCE' : directionSignal;
  cell.append(badge);
  if (!score) {
    cell.append('Score pending');
  } else if (!reference && directionSignal !== 'WAIT') {
    cell.append(formatScore(score.score));
  } else if (score.buy_pct === score.sell_pct) {
    cell.append('BUY ' + formatScore(score.buy_pct) + ' / SELL ' + formatScore(score.sell_pct));
  } else {
    const direction = score.buy_pct > score.sell_pct ? 'BUY' : 'SELL';
    cell.append(direction + ' score ' + formatScore(score.score));
  }
  if (reference) cell.append(' · ' + score.date);
  if (!reference && directionSignal !== 'WAIT') {
    const eligibility = document.createElement('small');
    eligibility.className = 'entry-status';
    eligibility.textContent = signal === 'WAIT' ? 'Entry blocked' : paper ? 'Paper entry eligible' : 'Checks passed';
    if (option.blockers.length) eligibility.title = option.blockers.join('\n');
    cell.append(eligibility);
  }
  return cell;
}

function renderOptions(options) {
  if (!options) return;
  updateExpiry(optionExpiry, options.expiries, options.expiry);
  const hasQuote = options.rows.some(option => option.ltp != null);
  el('option-reason').textContent = hasQuote ? '' : options.reason;
  const paper = options.strategy === 'nifty_long';
  el('option-rows').replaceChildren(...options.rows.map(option => {
    const row = makeRow([
      option.strike.toLocaleString('en-IN') + ' ' + option.side,
      formatPrice(option.ltp), formatVolume(option.volume),
    ]);
    row.insertCell().append(optionSignal(option, paper));
    row.classList.add(option.signal.toLowerCase());
    return row;
  }));
}

async function refresh(selectionChanged = false) {
  if (activeRequest && !selectionChanged) return;
  activeRequest?.abort();

  const request = new AbortController();
  activeRequest = request;
  const optionView = window.location.hash === '#chain';
  const query = new URLSearchParams({ market: market.value });
  if (optionView) {
    query.set('include_options', 'true');
    if (optionExpiry.value) query.set('option_expiry', optionExpiry.value);
    if (!blockExpiryDay.disabled && blockExpiryDay.checked) query.set('block_expiry_day', 'true');
  } else if (expiry.value) {
    query.set('expiry', expiry.value);
  }
  connection('neutral', 'Checking Kite');
  refreshButton.disabled = true;
  if (selectionChanged) clearSnapshot();

  try {
    const response = await fetch('/api/snapshot?' + query, {
      cache: 'no-store',
      signal: request.signal,
    });
    const data = await response.json();
    if (request !== activeRequest) return;
    if (!response.ok) {
      if (response.status === 404 && query.has('expiry')) resetExpiry(expiry);
      throw new Error(typeof data.detail === 'string' ? data.detail : 'Could not load market data.');
    }

    connection('good', 'Kite connected');
    el('updated').textContent = 'Updated ' + clock.format(new Date(data.as_of)) + ' IST';
    el('reason').textContent = '';
    if (optionView) {
      renderOptions(data.options);
    } else {
      updateExpiry(expiry, data.expiries, data.expiry);
      renderMarket(data);
    }
  } catch (error) {
    if (request !== activeRequest) return;
    clearSnapshot();
    connection('bad', 'Kite unavailable');
    el('updated').textContent = '';
    el('reason').textContent = error.message;
  } finally {
    if (request === activeRequest) {
      activeRequest = null;
      refreshButton.disabled = false;
    }
  }
}

market.addEventListener('change', () => {
  updateView();
  resetExpiry(expiry);
  resetExpiry(optionExpiry);
  refresh(true);
});
expiry.addEventListener('change', () => refresh(true));
optionExpiry.addEventListener('change', () => refresh(true));
blockExpiryDay.addEventListener('change', () => refresh(true));
refreshButton.addEventListener('click', () => refresh());
refresh();
setInterval(refresh, 30000);
