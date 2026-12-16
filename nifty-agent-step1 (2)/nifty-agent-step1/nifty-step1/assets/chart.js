(() => {
  const canvas = document.getElementById('market-chart');
  const context = canvas.getContext('2d');
  const time = new Intl.DateTimeFormat('en-IN', {
    timeZone: 'Asia/Kolkata', hour: '2-digit', minute: '2-digit', hour12: false,
  });
  const number = new Intl.NumberFormat('en-IN', { maximumFractionDigits: 2, minimumFractionDigits: 2 });
  const value = (id, price) => { document.getElementById(id).textContent = price == null ? '—' : number.format(price); };
  let bars = [];

  function series(data) {
    let ema9 = data[0].close, ema21 = ema9, volume = 0, weighted = 0;
    return data.map(bar => {
      ema9 += (bar.close - ema9) * (2 / 10);
      ema21 += (bar.close - ema21) * (2 / 22);
      volume += bar.volume;
      weighted += ((bar.high + bar.low + bar.close) / 3) * bar.volume;
      return { ema9, ema21, vwap: volume > 0 ? weighted / volume : null };
    });
  }

  function redraw() {
    const { width, height } = canvas.getBoundingClientRect();
    if (!width || !height) return;
    const dpr = window.devicePixelRatio || 1;
    canvas.width = width * dpr;
    canvas.height = height * dpr;
    context.setTransform(dpr, 0, 0, dpr, 0, 0);
    if (!bars.length) return;

    const colors = getComputedStyle(document.documentElement);
    const color = key => colors.getPropertyValue(key).trim();
    const overlay = series(bars);
    const left = 7, right = width - 64, top = 10, bottom = height - 23;
    if (right <= left) return;
    const priceBottom = bottom - 32;
    const indicators = overlay.flatMap(row => Object.values(row).filter(Number.isFinite));
    const low = Math.min(...bars.map(bar => bar.low), ...indicators);
    const high = Math.max(...bars.map(bar => bar.high), ...indicators);
    const pad = (high - low || Math.max(high * .001, 1)) * .09;
    const step = (right - left) / bars.length;
    const x = i => left + (i + .5) * step;
    const y = price => top + (high + pad - price) / (high - low + 2 * pad) * (priceBottom - top);
    const maxVolume = Math.max(1, ...bars.map(bar => bar.volume));

    context.font = '10px system-ui';
    context.textBaseline = 'middle';
    for (let i = 0; i <= 5; i++) {
      const lineY = top + (priceBottom - top) * i / 5;
      const price = high + pad - (high - low + 2 * pad) * i / 5;
      context.strokeStyle = color('--grid');
      context.beginPath(); context.moveTo(left, lineY); context.lineTo(right, lineY); context.stroke();
      context.fillStyle = color('--axis');
      context.fillText(number.format(price), right + 5, lineY);
    }
    const labels = Math.min(bars.length, width < 400 ? 5 : 8);
    context.textAlign = 'center';
    for (let i = 0; i < labels; i++) {
      const idx = Math.round(i * (bars.length - 1) / Math.max(1, labels - 1));
      context.strokeStyle = color('--grid');
      context.beginPath(); context.moveTo(x(idx), top); context.lineTo(x(idx), bottom); context.stroke();
      context.fillStyle = color('--axis');
      context.fillText(time.format(new Date(bars[idx].date)), Math.max(17, x(idx)), bottom + 12);
    }
    context.textAlign = 'left';
    bars.forEach((bar, idx) => {
      context.fillStyle = context.strokeStyle = color(bar.close >= bar.open ? '--candle-up' : '--candle-down');
      const body = Math.max(1, Math.min(9, step * .65));
      context.beginPath(); context.moveTo(x(idx), y(bar.high)); context.lineTo(x(idx), y(bar.low)); context.stroke();
      context.fillRect(x(idx) - body / 2, Math.min(y(bar.open), y(bar.close)), body,
        Math.max(1, Math.abs(y(bar.open) - y(bar.close))));
      context.globalAlpha = .33;
      const volumeHeight = bar.volume / maxVolume * 27;
      context.fillRect(x(idx) - body / 2, bottom - volumeHeight, body, volumeHeight);
      context.globalAlpha = 1;
    });
    for (const [key, ink] of [['ema9', '#1466f5'], ['ema21', '#ed8109'], ['vwap', '#a347f4']]) {
      context.strokeStyle = ink;
      context.lineWidth = 1.5;
      context.beginPath();
      let started = false;
      overlay.forEach((row, idx) => {
        if (!Number.isFinite(row[key])) return;
        if (started) context.lineTo(x(idx), y(row[key]));
        else { context.moveTo(x(idx), y(row[key])); started = true; }
      });
      context.stroke();
    }
  }

  function show(data) {
    const current = data?.candles ?? [];
    const prior = data?.reference_score;
    bars = current.length ? current : (prior?.candles ?? []);
    const historical = !current.length && bars.length > 0;
    const analysis = historical ? prior : data?.analysis;
    const latest = bars.length ? series(bars).at(-1) : {};
    value('ema9-value', latest.ema9);
    value('ema21-value', latest.ema21);
    value('vwap-value', latest.vwap);
    value('rsi-value', analysis?.rsi);
    value('adx-value', analysis?.adx);
    document.getElementById('volume-value').textContent = analysis?.volume_ratio == null ? '—' : analysis.volume_ratio.toFixed(2) + '×';
    document.getElementById('chart-source').textContent = historical ? '5 min · Prior ' + prior.date : '5 min';
    document.getElementById('chart-empty').hidden = bars.length > 0;
    canvas.setAttribute('aria-label', historical ? 'Futures candlestick chart from ' + prior.date : 'Futures five-minute candlestick chart');
    redraw();
  }

  window.futuresChart = { show, redraw };
  new ResizeObserver(redraw).observe(canvas);
})();
