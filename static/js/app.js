// ===== StockPulse — Frontend Application =====

let priceChart = null;
let rsiChart = null;
let macdChart = null;
let mfiChart = null;
let drawdownChart = null;
let backtestChart = null;
let currentTicker = null;
let sseSource = null;

// ===== Theme Management =====
function toggleTheme() {
    const html = document.documentElement;
    const current = html.getAttribute('data-theme');
    const next = current === 'dark' ? 'light' : 'dark';
    html.setAttribute('data-theme', next);
    localStorage.setItem('stockpulse_theme', next);
    document.getElementById('theme-icon').textContent = next === 'dark' ? '\u263D' : '\u2600';
}

function loadTheme() {
    const saved = localStorage.getItem('stockpulse_theme') || 'dark';
    document.documentElement.setAttribute('data-theme', saved);
    document.getElementById('theme-icon').textContent = saved === 'dark' ? '\u263D' : '\u2600';
}

// ===== Notifications =====
function showNotification(message, type = 'info') {
    const toast = document.getElementById('notification-toast');
    toast.textContent = message;
    toast.className = `notification-toast ${type}`;
    toast.style.display = 'block';
    setTimeout(() => { toast.style.display = 'none'; }, 4000);
}

// ===== View Management =====
function showView(view) {
    document.querySelectorAll('.view').forEach(v => v.classList.remove('active'));
    document.querySelectorAll('.nav-btn').forEach(b => b.classList.remove('active'));
    document.getElementById(`view-${view}`).classList.add('active');
    document.querySelector(`[data-view="${view}"]`).classList.add('active');

    if (view === 'sectors' && !document.getElementById('sector-data').querySelector('table')) loadSectors();
    if (view === 'heatmap' && !document.getElementById('heatmap-container').querySelector('.heatmap-sector')) loadHeatmap();
    if (view === 'watchlist') renderWatchlistUI();
    if (view === 'portfolio') loadPortfolio();
    if (view === 'alerts') loadAlerts();
}

// ===== Stock Analysis =====
function quickAnalyze(ticker) {
    document.getElementById('ticker-input').value = ticker;
    analyzeStock();
}

async function analyzeStock() {
    const ticker = document.getElementById('ticker-input').value.trim().toUpperCase();
    if (!ticker) return;
    currentTicker = ticker;
    showView('dashboard');
    document.getElementById('loading').style.display = 'flex';
    document.getElementById('loading-text').textContent = `Analyzing ${ticker}...`;

    try {
        const resp = await fetch(`/api/analyze/${ticker}`);
        const data = await resp.json();
        if (data.error) { alert(`Error: ${data.error}`); return; }
        renderAnalysis(data);
        document.getElementById('analysis-section').style.display = 'block';
        document.getElementById('options-section').style.display = 'none';
        document.getElementById('backtest-section').style.display = 'none';
        document.getElementById('analysis-section').scrollIntoView({ behavior: 'smooth' });
    } catch (err) {
        alert(`Failed to analyze stock: ${err.message}`);
    } finally {
        document.getElementById('loading').style.display = 'none';
    }
}

function renderAnalysis(data) {
    renderStockHeader(data.stock_info);
    renderEarningsBanner(data.earnings);
    renderRecommendation(data.recommendation);
    renderPriceChart(data.chart_data);
    renderRSIChart(data.chart_data);
    renderMACDChart(data.chart_data);
    renderMFIChart(data.chart_data);
    renderDrawdownChart(data.risk_metrics);
    renderRiskMetrics(data.risk_metrics);
    renderRelativeStrength(data.risk_metrics);
    renderTechnicalSignals(data.technical);
    renderFibonacciLevels(data.fibonacci);
    renderFundamentals(data.fundamental);
    renderSentiment(data.sentiment);
    renderEarningsData(data.earnings);
    renderStockMacro(data.macro);
    renderPriceTargets(data.recommendation.price_targets, data.recommendation.timing);
    renderGapAnalysis(data.gaps);
    renderRiskFactors(data.recommendation.risk_factors);
}

// ===== Stock Header =====
function renderStockHeader(info) {
    const el = document.getElementById('stock-header');
    const changeColor = info.current_price >= (info.previous_close || 0) ? 'text-green' : 'text-red';
    el.innerHTML = `
        <div>
            <div class="stock-name">${info.name}</div>
            <span class="stock-meta">${info.sector} &middot; ${info.industry}</span>
        </div>
        <span class="stock-ticker">${info.ticker}</span>
        <div class="stock-price ${changeColor}">$${info.current_price.toFixed(2)}</div>
        <div class="stock-meta">
            52W: $${(info.fifty_two_week_low || 0).toFixed(2)} — $${(info.fifty_two_week_high || 0).toFixed(2)}
            &nbsp;&middot;&nbsp; Beta: ${(info.beta || 0).toFixed(2)}
            &nbsp;&middot;&nbsp; P/E: ${info.pe_ratio ? info.pe_ratio.toFixed(1) : 'N/A'}
        </div>
        <button class="watchlist-add-btn" onclick="addToWatchlist('${info.ticker}')" title="Add to Watchlist">+ Watch</button>
    `;
}

// ===== Earnings Banner =====
function renderEarningsBanner(earnings) {
    const el = document.getElementById('earnings-banner');
    if (!earnings || !earnings.available || !earnings.earnings_proximity_warning) { el.style.display = 'none'; return; }
    const proximity = earnings.earnings_proximity_warning;
    const cls = proximity === 'IMMINENT' ? 'critical' : proximity === 'THIS WEEK' ? 'warning' : 'info';
    el.style.display = 'block';
    el.className = `earnings-banner ${cls}`;
    el.innerHTML = `
        <span class="earnings-icon">&#9888;</span>
        <span><strong>Earnings ${proximity}</strong> — ${earnings.next_earnings} (${earnings.days_until_earnings} days).
        ${proximity === 'IMMINENT' ? 'Expect elevated volatility. Size positions carefully.' : 'Plan your position accordingly.'}</span>
    `;
}

// ===== Recommendation Banner =====
function renderRecommendation(rec) {
    const el = document.getElementById('recommendation-banner');
    const action = rec.action;
    let cls = 'hold';
    if (action.includes('BUY')) cls = 'buy';
    else if (action.includes('SELL')) cls = 'sell';
    const actionColor = cls === 'buy' ? 'text-green' : cls === 'sell' ? 'text-red' : 'text-yellow';
    const regime = rec.market_regime || {};
    const regimeCls = regime.regime === 'BULL' ? 'text-green' : regime.regime === 'BEAR' ? 'text-red' : 'text-yellow';
    el.className = `rec-banner ${cls}`;
    el.innerHTML = `
        <div class="rec-action ${actionColor}">${action}</div>
        <div class="rec-score">Composite Score: ${rec.composite_score} &middot; Confidence: ${rec.confidence}
            &middot; Market Regime: <span class="${regimeCls}">${regime.regime || 'N/A'}</span></div>
        <div class="rec-advice">${rec.advice}</div>
        <div class="rec-timing">${rec.timing.suggestion}</div>
        <div class="rec-scores">
            <div class="rec-score-item"><div class="score-label">Technical</div><div class="score-val">${rec.component_scores.technical}</div></div>
            <div class="rec-score-item"><div class="score-label">Fundamental</div><div class="score-val">${rec.component_scores.fundamental}</div></div>
            <div class="rec-score-item"><div class="score-label">Sentiment</div><div class="score-val">${rec.component_scores.sentiment}</div></div>
            <div class="rec-score-item"><div class="score-label">Macro</div><div class="score-val">${rec.component_scores.macro}</div></div>
            ${rec.risk_adjustment ? `<div class="rec-score-item"><div class="score-label">Risk Adj.</div><div class="score-val">${rec.risk_adjustment}</div></div>` : ''}
        </div>
    `;
}

// ===== Charts =====
function renderPriceChart(chartData) {
    if (priceChart) priceChart.destroy();
    const ctx = document.getElementById('priceChart').getContext('2d');
    const datasets = [{ label: 'Price', data: chartData.close, borderColor: '#3b82f6', backgroundColor: 'rgba(59, 130, 246, 0.08)', borderWidth: 2, fill: true, pointRadius: 0, tension: 0.1 }];
    if (chartData.sma20) datasets.push({ label: 'SMA 20', data: chartData.sma20, borderColor: '#f59e0b', borderWidth: 1.5, pointRadius: 0, borderDash: [4, 4] });
    if (chartData.sma50) datasets.push({ label: 'SMA 50', data: chartData.sma50, borderColor: '#8b5cf6', borderWidth: 1.5, pointRadius: 0, borderDash: [6, 3] });
    priceChart = new Chart(ctx, { type: 'line', data: { labels: chartData.dates, datasets }, options: chartOptions() });
}

function renderRSIChart(chartData) {
    if (!chartData.rsi) return;
    if (rsiChart) rsiChart.destroy();
    const ctx = document.getElementById('rsiChart').getContext('2d');
    rsiChart = new Chart(ctx, {
        type: 'line',
        data: { labels: chartData.dates, datasets: [{ label: 'RSI', data: chartData.rsi, borderColor: '#06b6d4', borderWidth: 2, pointRadius: 0, fill: false }] },
        options: { ...chartOptions(), plugins: { legend: { display: false } }, scales: { ...chartOptions().scales, y: { min: 0, max: 100, ticks: { color: '#5a6477', stepSize: 20, font: { size: 10 } }, grid: { color: 'rgba(42, 53, 80, 0.3)' } } } },
        plugins: [rsiZonesPlugin()]
    });
}

function renderMACDChart(chartData) {
    if (!chartData.macd) return;
    if (macdChart) macdChart.destroy();
    const ctx = document.getElementById('macdChart').getContext('2d');
    const histColors = chartData.macd_hist.map(v => v >= 0 ? 'rgba(16, 185, 129, 0.7)' : 'rgba(239, 68, 68, 0.7)');
    macdChart = new Chart(ctx, {
        type: 'bar',
        data: { labels: chartData.dates, datasets: [
            { type: 'bar', label: 'Histogram', data: chartData.macd_hist, backgroundColor: histColors, borderWidth: 0, barPercentage: 0.6, order: 2 },
            { type: 'line', label: 'MACD', data: chartData.macd, borderColor: '#3b82f6', borderWidth: 1.5, pointRadius: 0, order: 1 },
            { type: 'line', label: 'Signal', data: chartData.macd_signal, borderColor: '#f97316', borderWidth: 1.5, pointRadius: 0, borderDash: [4, 4], order: 1 }
        ]},
        options: chartOptions()
    });
}

function renderMFIChart(chartData) {
    if (!chartData.mfi) return;
    if (mfiChart) mfiChart.destroy();
    const ctx = document.getElementById('mfiChart').getContext('2d');
    mfiChart = new Chart(ctx, {
        type: 'line',
        data: { labels: chartData.dates, datasets: [{ label: 'MFI', data: chartData.mfi, borderColor: '#8b5cf6', borderWidth: 2, pointRadius: 0, fill: false }] },
        options: { ...chartOptions(), plugins: { legend: { display: false } }, scales: { ...chartOptions().scales, y: { min: 0, max: 100, ticks: { color: '#5a6477', stepSize: 20, font: { size: 10 } }, grid: { color: 'rgba(42, 53, 80, 0.3)' } } } },
        plugins: [mfiZonesPlugin()]
    });
}

function renderDrawdownChart(riskMetrics) {
    if (!riskMetrics || riskMetrics.error || !riskMetrics.drawdown_chart) return;
    if (drawdownChart) drawdownChart.destroy();
    const ctx = document.getElementById('drawdownChart').getContext('2d');
    const dd = riskMetrics.drawdown_chart;
    drawdownChart = new Chart(ctx, {
        type: 'line',
        data: { labels: dd.dates, datasets: [{ label: 'Drawdown %', data: dd.values, borderColor: '#ef4444', backgroundColor: 'rgba(239, 68, 68, 0.15)', borderWidth: 1.5, pointRadius: 0, fill: true }] },
        options: { ...chartOptions(), plugins: { legend: { display: false } }, scales: { ...chartOptions().scales, y: { max: 0, ticks: { color: '#5a6477', font: { size: 10 }, callback: v => v + '%' }, grid: { color: 'rgba(42, 53, 80, 0.3)' } } } }
    });
}

// ===== Risk Metrics =====
function renderRiskMetrics(rm) {
    const el = document.getElementById('risk-metrics');
    if (!rm || rm.error) { el.innerHTML = '<div class="text-muted">Risk data unavailable</div>'; return; }
    const rr = rm.risk_rating;
    const rrCls = rr.score >= 7 ? 'bg-red' : rr.score >= 5 ? 'bg-yellow' : 'bg-green';
    el.innerHTML = `
        <div style="margin-bottom:12px">
            <span class="metric-rating ${rrCls}" style="font-size:14px; padding:6px 16px;">${rr.label} (${rr.score}/10)</span>
            <span class="vol-regime ${rm.volatility_regime === 'EXPANDING' ? 'bg-red' : rm.volatility_regime === 'CONTRACTING' ? 'bg-green' : 'bg-yellow'}" style="margin-left:8px; font-size:11px; padding:3px 8px; border-radius:4px;">Vol: ${rm.volatility_regime}</span>
        </div>
        <div style="font-size:13px; color:var(--text-secondary); margin-bottom:12px">${rm.summary}</div>
        <div class="risk-grid">
            <div class="risk-metric"><span class="risk-label">Sharpe</span><span class="risk-value ${rm.sharpe_ratio >= 1 ? 'text-green' : rm.sharpe_ratio < 0 ? 'text-red' : 'text-yellow'}">${rm.sharpe_ratio}</span></div>
            <div class="risk-metric"><span class="risk-label">Sortino</span><span class="risk-value">${rm.sortino_ratio}</span></div>
            <div class="risk-metric"><span class="risk-label">Max DD</span><span class="risk-value text-red">${rm.max_drawdown}%</span></div>
            <div class="risk-metric"><span class="risk-label">Current DD</span><span class="risk-value">${rm.current_drawdown}%</span></div>
            <div class="risk-metric"><span class="risk-label">Volatility</span><span class="risk-value">${rm.annualized_volatility}%</span></div>
            <div class="risk-metric"><span class="risk-label">VaR (95%)</span><span class="risk-value text-red">${rm.var_95}%</span></div>
            <div class="risk-metric"><span class="risk-label">Win Rate</span><span class="risk-value ${rm.win_rate > 52 ? 'text-green' : 'text-red'}">${rm.win_rate}%</span></div>
            <div class="risk-metric"><span class="risk-label">Profit Factor</span><span class="risk-value">${rm.profit_factor}</span></div>
            <div class="risk-metric"><span class="risk-label">Beta</span><span class="risk-value">${rm.beta ?? 'N/A'}</span></div>
            <div class="risk-metric"><span class="risk-label">Alpha</span><span class="risk-value ${(rm.alpha || 0) > 0 ? 'text-green' : 'text-red'}">${rm.alpha ?? 'N/A'}%</span></div>
            <div class="risk-metric"><span class="risk-label">Return (1Y)</span><span class="risk-value ${rm.annualized_return > 0 ? 'text-green' : 'text-red'}">${rm.annualized_return}%</span></div>
            <div class="risk-metric"><span class="risk-label">Calmar</span><span class="risk-value">${rm.calmar_ratio}</span></div>
        </div>
    `;
}

// ===== Relative Strength =====
function renderRelativeStrength(rm) {
    const el = document.getElementById('relative-strength');
    if (!rm || rm.error || !rm.relative_strength || !rm.relative_strength.available) {
        el.innerHTML = '<div class="text-muted">Relative strength data unavailable</div>'; return;
    }
    const rs = rm.relative_strength;
    const statusCls = rs.status === 'OUTPERFORMING' ? 'bg-green' : rs.status === 'UNDERPERFORMING' ? 'bg-red' : 'bg-yellow';
    let html = `<div style="margin-bottom:12px"><span class="metric-rating ${statusCls}" style="font-size:14px; padding:6px 16px;">${rs.status}</span></div>
        <table class="mini-table"><thead><tr><th>Period</th><th>Stock</th><th>SPY</th><th>Spread</th></tr></thead><tbody>`;
    const periodLabels = { '1w': '1 Week', '1m': '1 Month', '3m': '3 Months', '6m': '6 Months', '1y': '1 Year' };
    for (const [key, label] of Object.entries(periodLabels)) {
        const p = (rs.periods || {})[key];
        if (!p) continue;
        const spreadCls = p.spread > 0 ? 'text-green' : 'text-red';
        html += `<tr><td>${label}</td><td class="${p.stock > 0 ? 'text-green' : 'text-red'}">${p.stock > 0 ? '+' : ''}${p.stock}%</td><td class="${p.spy > 0 ? 'text-green' : 'text-red'}">${p.spy > 0 ? '+' : ''}${p.spy}%</td><td class="${spreadCls}" style="font-weight:700">${p.spread > 0 ? '+' : ''}${p.spread}%</td></tr>`;
    }
    html += '</tbody></table>';
    el.innerHTML = html;
}

// ===== Technical Signals =====
function renderTechnicalSignals(tech) {
    const el = document.getElementById('tech-signals');
    const overallClass = tech.overall.includes('BUY') ? 'buy' : tech.overall.includes('SELL') ? 'sell' : 'hold';
    let html = `<div style="margin-bottom:12px"><span class="signal-badge ${overallClass}" style="font-size:14px; padding:6px 16px;">${tech.overall}</span><span style="margin-left:10px; font-size:13px; color:var(--text-secondary)">Score: ${tech.score}</span></div>
        <div style="font-size:13px; color:var(--text-secondary); margin-bottom:12px">${tech.summary}</div>`;
    tech.signals.forEach(s => {
        const cls = s.signal.toLowerCase().replace(' ', '-');
        html += `<div class="signal-item"><span class="signal-badge ${cls}">${s.signal}</span><div><div class="signal-indicator">${s.indicator}${s.value !== null && s.value !== undefined ? ` (${s.value})` : ''}</div><div class="signal-reason">${s.reason}</div></div></div>`;
    });
    el.innerHTML = html;
}

// ===== Fibonacci Levels =====
function renderFibonacciLevels(fib) {
    const el = document.getElementById('fib-levels');
    if (!fib || !fib.available) { el.innerHTML = '<div class="text-muted">Fibonacci data unavailable</div>'; return; }
    const trendCls = fib.trend === 'UPTREND' ? 'text-green' : 'text-red';
    const zoneCls = fib.zone.significance === 'CRITICAL' ? 'bg-red' : fib.zone.significance === 'HIGH' ? 'bg-yellow' : 'bg-green';
    let html = `<div style="margin-bottom:12px"><span class="${trendCls}" style="font-weight:700">${fib.trend}</span><span class="metric-rating ${zoneCls}" style="margin-left:8px">${fib.zone.zone}</span></div>
        <div style="font-size:13px; color:var(--text-secondary); margin-bottom:12px">${fib.summary}</div>
        <div style="font-size:12px; color:var(--text-muted); margin-bottom:8px">Swing: $${fib.swing_low} — $${fib.swing_high}</div>`;
    fib.levels.forEach(l => {
        const cls = l.is_support ? 'text-green' : l.is_resistance ? 'text-red' : '';
        html += `<div class="fib-level ${l.is_current_zone ? 'fib-current' : ''}"><span class="fib-label">${l.label}</span><span class="fib-price ${cls}">$${l.price}</span><span class="fib-distance">${l.distance > 0 ? '+' : ''}${l.distance}%</span></div>`;
    });
    if (fib.extensions && fib.extensions.length > 0) {
        html += '<div style="margin-top:12px; font-size:11px; color:var(--text-muted); text-transform:uppercase; letter-spacing:0.5px;">Extensions</div>';
        fib.extensions.forEach(e => { html += `<div class="fib-level"><span class="fib-label">${e.label}</span><span class="fib-price">$${e.price}</span><span class="fib-distance">${e.distance > 0 ? '+' : ''}${e.distance}%</span></div>`; });
    }
    el.innerHTML = html;
}

// ===== Fundamentals =====
function renderFundamentals(fund) {
    const el = document.getElementById('fund-metrics');
    const overallClass = fund.overall.includes('BUY') ? 'buy' : fund.overall.includes('SELL') || fund.overall === 'UNDERPERFORM' ? 'sell' : 'hold';
    let html = `<div style="margin-bottom:12px"><span class="signal-badge ${overallClass}" style="font-size:14px; padding:6px 16px;">${fund.overall}</span><span style="margin-left:10px; font-size:13px; color:var(--text-secondary)">Score: ${fund.score}</span></div>
        <div style="font-size:13px; color:var(--text-secondary); margin-bottom:12px">${fund.summary}</div>`;
    fund.metrics.forEach(m => {
        const ratingCls = getRatingClass(m.rating);
        html += `<div class="metric-item"><span class="metric-name">${m.name}</span><div><span class="metric-value">${m.value}</span><span class="metric-rating ${ratingCls}">${m.rating}</span></div></div>`;
    });
    el.innerHTML = html;
}

function getRatingClass(rating) {
    const positive = ['EXCELLENT', 'UNDERVALUED', 'HIGH', 'STRONG', 'LOW RISK', 'POSITIVE', 'GOOD'];
    const negative = ['OVERVALUED', 'NEGATIVE', 'DECLINING', 'HIGH RISK', 'WEAK'];
    if (positive.includes(rating)) return 'bg-green';
    if (negative.includes(rating)) return 'bg-red';
    return 'bg-yellow';
}

// ===== Sentiment =====
function renderSentiment(sent) {
    const el = document.getElementById('sentiment-data');
    const total = sent.article_count || 1;
    const posPct = ((sent.positive_count || 0) / total * 100).toFixed(0);
    const negPct = ((sent.negative_count || 0) / total * 100).toFixed(0);
    const neuPct = ((sent.neutral_count || 0) / total * 100).toFixed(0);
    const sentClass = sent.overall_sentiment.includes('BULL') ? 'positive' : sent.overall_sentiment.includes('BEAR') ? 'negative' : 'neutral';
    let html = `<div style="margin-bottom:12px"><span class="signal-badge ${sentClass}" style="font-size:14px; padding:6px 16px;">${sent.overall_sentiment}</span><span style="margin-left:10px; font-size:13px; color:var(--text-secondary)">Score: ${sent.sentiment_score}</span></div>
        <div style="font-size:13px; color:var(--text-secondary); margin-bottom:8px">${sent.summary}</div>
        <div class="sentiment-bar"><div class="positive-bar" style="width:${posPct}%"></div><div class="neutral-bar" style="width:${neuPct}%"></div><div class="negative-bar" style="width:${negPct}%"></div></div>
        <div class="sentiment-summary"><span class="text-green">${posPct}% Positive</span><span class="text-muted">${neuPct}% Neutral</span><span class="text-red">${negPct}% Negative</span></div>`;
    if (sent.articles && sent.articles.length > 0) {
        html += '<div style="margin-top:16px">';
        sent.articles.slice(0, 6).forEach(a => {
            const sentCls = a.sentiment === 'POSITIVE' ? 'positive' : a.sentiment === 'NEGATIVE' ? 'negative' : 'neutral';
            html += `<div class="news-item"><div class="news-title">${a.url ? `<a href="${a.url}" target="_blank">${escapeHtml(a.title)}</a>` : escapeHtml(a.title)}</div><div class="news-meta"><span class="signal-badge ${sentCls}" style="font-size:10px; padding:1px 6px;">${a.sentiment}</span><span>${a.source || ''}</span><span>${a.published || ''}</span></div></div>`;
        });
        html += '</div>';
    }
    el.innerHTML = html;
}

// ===== Earnings Data =====
function renderEarningsData(earnings) {
    const el = document.getElementById('earnings-data');
    if (!earnings || !earnings.available) { el.innerHTML = '<div class="text-muted">Earnings data unavailable</div>'; return; }
    let html = `<div style="font-size:13px; color:var(--text-secondary); margin-bottom:12px">${earnings.summary}</div>`;
    if (earnings.next_earnings) {
        const proxCls = earnings.earnings_proximity_warning === 'IMMINENT' ? 'bg-red' : earnings.earnings_proximity_warning === 'THIS WEEK' ? 'bg-yellow' : 'bg-green';
        html += `<div class="metric-item"><span class="metric-name">Next Earnings</span><div><span class="metric-value">${earnings.next_earnings}</span>${earnings.earnings_proximity_warning ? `<span class="metric-rating ${proxCls}">${earnings.earnings_proximity_warning}</span>` : ''}</div></div>`;
    }
    if (earnings.beat_rate !== undefined) html += `<div class="metric-item"><span class="metric-name">Beat Rate</span><span class="metric-value ${earnings.beat_rate > 50 ? 'text-green' : 'text-red'}">${earnings.beat_rate}%</span></div>`;
    if (earnings.history && earnings.history.length > 0) {
        html += '<div style="margin-top:12px; font-size:11px; color:var(--text-muted); text-transform:uppercase; margin-bottom:8px;">Recent Quarters</div>';
        earnings.history.forEach(h => {
            const vCls = h.verdict === 'BEAT' ? 'bg-green' : h.verdict === 'MISS' ? 'bg-red' : 'bg-yellow';
            html += `<div class="metric-item"><span class="metric-name">${h.date}</span><div><span style="font-size:12px; color:var(--text-secondary)">Est: ${h.estimate} / Act: ${h.actual}</span><span class="metric-rating ${vCls}">${h.verdict}${h.surprise_pct ? ` (${h.surprise_pct > 0 ? '+' : ''}${h.surprise_pct}%)` : ''}</span></div></div>`;
        });
    }
    el.innerHTML = html;
}

// ===== Gap Analysis =====
function renderGapAnalysis(gaps) {
    const el = document.getElementById('gap-analysis');
    if (!gaps || gaps.length === 0) { el.innerHTML = '<div class="text-muted">No significant gaps detected in the last year.</div>'; return; }
    let html = `<div style="font-size:13px; color:var(--text-secondary); margin-bottom:12px">${gaps.length} significant gap(s) detected.</div>`;
    gaps.slice(-6).reverse().forEach(g => {
        const cls = g.type === 'GAP UP' ? 'positive' : 'negative';
        const filled = g.filled ? '<span class="text-muted">(Filled)</span>' : '<span class="text-yellow">(Unfilled)</span>';
        html += `<div class="signal-item"><span class="signal-badge ${cls}">${g.type}</span><div><div class="signal-indicator">${g.date} — ${g.size_pct}% gap ${filled}</div><div class="signal-reason">From $${g.prev_close} to $${g.open}${g.days_ago === 0 ? ' (today)' : ` (${g.days_ago} days ago)`}</div></div></div>`;
    });
    el.innerHTML = html;
}

// ===== Stock Macro =====
function renderStockMacro(macro) {
    const el = document.getElementById('stock-macro');
    const outlookClass = macro.outlook.includes('FAVORABLE') ? 'positive' : macro.outlook.includes('UNFAVORABLE') ? 'negative' : 'neutral';
    let html = `<div style="margin-bottom:12px"><span class="signal-badge ${outlookClass}" style="font-size:14px; padding:6px 16px;">${macro.outlook}</span><span style="margin-left:10px; font-size:13px; color:var(--text-secondary)">Sector: ${macro.sector}</span></div>
        <div style="font-size:13px; color:var(--text-secondary); margin-bottom:12px">${macro.summary}</div>`;
    macro.factors.forEach(f => {
        const impactCls = f.impact_on_stock === 'POSITIVE' ? 'positive' : f.impact_on_stock === 'NEGATIVE' ? 'negative' : 'neutral';
        html += `<div class="signal-item"><span class="signal-badge ${impactCls}">${f.impact_on_stock}</span><div><div class="signal-indicator">${f.factor}</div><div class="signal-reason">${f.description.substring(0, 120)}...</div></div></div>`;
    });
    el.innerHTML = html;
}

function renderPriceTargets(targets, timing) {
    const el = document.getElementById('price-targets');
    if (!targets) { el.innerHTML = '<div class="text-muted">Price target data unavailable</div>'; return; }
    el.innerHTML = `
        <div class="target-grid">
            <div class="target-item"><div class="target-label">Current Price</div><div class="target-value">$${targets.current}</div></div>
            <div class="target-item"><div class="target-label">Upside Target</div><div class="target-value text-green">$${targets.upside_target}</div><div class="target-pct text-green">${targets.upside_potential}</div></div>
            <div class="target-item"><div class="target-label">Downside Risk</div><div class="target-value text-red">$${targets.downside_risk}</div><div class="target-pct text-red">-${targets.downside_risk_pct}</div></div>
            <div class="target-item"><div class="target-label">Stop Loss</div><div class="target-value text-yellow">$${targets.stop_loss}</div></div>
        </div>
        <div style="margin-top:16px; padding:12px; background:rgba(0,0,0,0.2); border-radius:8px;">
            <div style="font-size:12px; color:var(--text-muted); text-transform:uppercase; margin-bottom:4px;">Timing</div>
            <div style="font-size:14px; font-weight:600;">${timing.suggestion}</div>
            <div style="font-size:12px; color:var(--text-muted); margin-top:4px;">Urgency: ${timing.urgency}</div>
        </div>`;
}

function renderRiskFactors(risks) {
    const el = document.getElementById('risk-factors');
    let html = '';
    risks.forEach(r => { html += `<div class="risk-item"><span class="risk-icon">&#9888;</span><span>${r}</span></div>`; });
    el.innerHTML = html;
}

// ===== Options Analysis (NEW) =====
async function loadOptionsAnalysis() {
    if (!currentTicker) return;
    const section = document.getElementById('options-section');
    const el = document.getElementById('options-data');
    section.style.display = 'block';
    el.innerHTML = '<div class="placeholder-card">Loading options data...</div>';

    try {
        const resp = await fetch(`/api/options/${currentTicker}`);
        const data = await resp.json();
        if (!data.available) { el.innerHTML = `<div class="text-muted">${data.error || 'No options data'}</div>`; return; }

        const pc = data.put_call_ratio;
        const iv = data.implied_volatility;
        const mp = data.max_pain;
        const pcCls = pc.sentiment.includes('BULL') ? 'positive' : pc.sentiment.includes('BEAR') ? 'negative' : 'neutral';
        const ivCls = iv.level === 'LOW' ? 'bg-green' : iv.level === 'HIGH' || iv.level === 'EXTREME' ? 'bg-red' : 'bg-yellow';
        const overallCls = data.overall_sentiment === 'BULLISH' ? 'buy' : data.overall_sentiment === 'BEARISH' ? 'sell' : 'hold';

        let html = `
            <div style="margin-bottom:16px"><span class="signal-badge ${overallCls}" style="font-size:14px; padding:6px 16px;">Options: ${data.overall_sentiment}</span>
            <span style="margin-left:8px; font-size:12px; color:var(--text-muted)">Exp: ${data.nearest_expiration}</span></div>
            <div style="font-size:13px; color:var(--text-secondary); margin-bottom:16px">${data.summary}</div>
            <div class="risk-grid" style="margin-bottom:16px">
                <div class="risk-metric"><span class="risk-label">P/C Ratio (Vol)</span><span class="risk-value">${pc.by_volume}</span></div>
                <div class="risk-metric"><span class="risk-label">P/C Ratio (OI)</span><span class="risk-value">${pc.by_open_interest}</span></div>
                <div class="risk-metric"><span class="risk-label">ATM IV</span><span class="risk-value">${iv.atm_iv || 'N/A'}%</span></div>
                <div class="risk-metric"><span class="risk-label">IV Level</span><span class="risk-value"><span class="metric-rating ${ivCls}">${iv.level}</span></span></div>
                <div class="risk-metric"><span class="risk-label">Max Pain</span><span class="risk-value">$${mp.price || 'N/A'}</span></div>
                <div class="risk-metric"><span class="risk-label">Distance</span><span class="risk-value">${mp.distance_pct || 0}%</span></div>
                <div class="risk-metric"><span class="risk-label">Call Volume</span><span class="risk-value">${(pc.total_call_volume || 0).toLocaleString()}</span></div>
                <div class="risk-metric"><span class="risk-label">Put Volume</span><span class="risk-value">${(pc.total_put_volume || 0).toLocaleString()}</span></div>
            </div>`;

        if (iv.term_structure) html += `<div style="font-size:13px; color:var(--text-secondary); margin-bottom:12px">${iv.term_structure}</div>`;
        if (mp.direction) html += `<div style="font-size:13px; color:var(--text-secondary); margin-bottom:16px">${mp.direction}</div>`;

        if (data.unusual_activity && data.unusual_activity.length > 0) {
            html += '<div style="font-size:11px; color:var(--text-muted); text-transform:uppercase; margin-bottom:8px;">Unusual Activity</div>';
            data.unusual_activity.slice(0, 5).forEach(u => {
                const uCls = u.type === 'CALL' ? 'positive' : 'negative';
                html += `<div class="signal-item"><span class="signal-badge ${uCls}">${u.type}</span><div><div class="signal-indicator">$${u.strike} — ${u.vol_oi_ratio}x vol/OI</div><div class="signal-reason">${u.note}</div></div></div>`;
            });
        }
        el.innerHTML = html;
    } catch (err) { el.innerHTML = `<div class="text-muted">Error: ${err.message}</div>`; }
}

// ===== Backtest (NEW) =====
async function loadBacktest() {
    if (!currentTicker) return;
    const section = document.getElementById('backtest-section');
    const el = document.getElementById('backtest-data');
    const canvas = document.getElementById('backtestChart');
    section.style.display = 'block';
    el.innerHTML = '<div class="placeholder-card">Running backtest... this may take a moment...</div>';
    canvas.style.display = 'none';

    try {
        const resp = await fetch(`/api/backtest/${currentTicker}?period=2y&capital=10000&strategy=signals`);
        const data = await resp.json();
        if (!data.available) { el.innerHTML = `<div class="text-muted">${data.error || 'Backtest unavailable'}</div>`; return; }

        const retCls = data.strategy_return >= 0 ? 'text-green' : 'text-red';
        const bhCls = data.buy_hold_return >= 0 ? 'text-green' : 'text-red';
        const outCls = data.outperformance >= 0 ? 'text-green' : 'text-red';

        let html = `
            <div style="font-size:13px; color:var(--text-secondary); margin-bottom:16px">${data.summary}</div>
            <div class="risk-grid" style="margin-bottom:16px">
                <div class="risk-metric"><span class="risk-label">Strategy Return</span><span class="risk-value ${retCls}">${data.strategy_return}%</span></div>
                <div class="risk-metric"><span class="risk-label">Buy & Hold</span><span class="risk-value ${bhCls}">${data.buy_hold_return}%</span></div>
                <div class="risk-metric"><span class="risk-label">Outperformance</span><span class="risk-value ${outCls}">${data.outperformance > 0 ? '+' : ''}${data.outperformance}%</span></div>
                <div class="risk-metric"><span class="risk-label">Final Value</span><span class="risk-value">$${data.final_value.toLocaleString()}</span></div>
                <div class="risk-metric"><span class="risk-label">Total Trades</span><span class="risk-value">${data.total_trades}</span></div>
                <div class="risk-metric"><span class="risk-label">Win Rate</span><span class="risk-value ${data.win_rate > 50 ? 'text-green' : 'text-red'}">${data.win_rate}%</span></div>
                <div class="risk-metric"><span class="risk-label">Avg Win</span><span class="risk-value text-green">${data.avg_win}%</span></div>
                <div class="risk-metric"><span class="risk-label">Avg Loss</span><span class="risk-value text-red">${data.avg_loss}%</span></div>
                <div class="risk-metric"><span class="risk-label">Profit Factor</span><span class="risk-value">${data.profit_factor}</span></div>
                <div class="risk-metric"><span class="risk-label">Max Drawdown</span><span class="risk-value text-red">${data.max_drawdown}%</span></div>
            </div>`;

        if (data.trades && data.trades.length > 0) {
            html += '<div style="font-size:11px; color:var(--text-muted); text-transform:uppercase; margin-bottom:8px;">Recent Trades</div><div class="table-scroll"><table class="scanner-table"><thead><tr><th>Date</th><th>Action</th><th>Price</th><th>Shares</th><th>P&L</th><th>Signal</th></tr></thead><tbody>';
            data.trades.forEach(t => {
                const pnlCls = (t.pnl || 0) >= 0 ? 'text-green' : 'text-red';
                html += `<tr><td>${t.date}</td><td><span class="signal-badge ${t.action.includes('BUY') ? 'buy' : 'sell'}">${t.action}</span></td><td>$${t.price}</td><td>${t.shares}</td><td class="${pnlCls}">${t.pnl ? '$' + t.pnl.toFixed(0) : '-'}</td><td style="font-size:12px">${t.signal}</td></tr>`;
            });
            html += '</tbody></table></div>';
        }
        el.innerHTML = html;

        // Equity curve chart
        if (data.equity_curve && data.equity_curve.length > 0) {
            canvas.style.display = 'block';
            if (backtestChart) backtestChart.destroy();
            backtestChart = new Chart(canvas.getContext('2d'), {
                type: 'line',
                data: { labels: data.equity_curve.map(e => e.date), datasets: [{ label: 'Portfolio Value', data: data.equity_curve.map(e => e.value), borderColor: '#3b82f6', backgroundColor: 'rgba(59, 130, 246, 0.08)', borderWidth: 2, fill: true, pointRadius: 0, tension: 0.1 }] },
                options: { ...chartOptions(), plugins: { legend: { display: false } } }
            });
        }
    } catch (err) { el.innerHTML = `<div class="text-muted">Error: ${err.message}</div>`; }
}

// ===== Export =====
function exportCSV() {
    if (!currentTicker) return;
    window.open(`/api/export/csv/${currentTicker}`, '_blank');
    showNotification(`Downloading ${currentTicker} CSV data`, 'success');
}

function exportReport() {
    if (!currentTicker) return;
    window.open(`/api/export/report/${currentTicker}`, '_blank');
    showNotification(`Downloading ${currentTicker} analysis report`, 'success');
}

// ===== Portfolio (NEW) =====
async function loadPortfolio() {
    try {
        const resp = await fetch('/api/portfolio');
        const data = await resp.json();
        renderPortfolioSummary(data.summary);
        renderPortfolioAllocation(data.allocation);
        renderPortfolioHoldings(data.holdings);
    } catch (err) { console.error('Portfolio load failed:', err); }
}

function renderPortfolioSummary(s) {
    const el = document.getElementById('portfolio-summary');
    if (!s || s.total_invested === 0) { el.innerHTML = '<div class="placeholder-card">No holdings yet. Add your first holding above.</div>'; return; }
    const pnlCls = s.total_pnl >= 0 ? 'text-green' : 'text-red';
    el.innerHTML = `
        <div class="risk-grid" style="margin:16px 0">
            <div class="risk-metric"><span class="risk-label">Invested</span><span class="risk-value">$${s.total_invested.toLocaleString()}</span></div>
            <div class="risk-metric"><span class="risk-label">Current Value</span><span class="risk-value">$${s.total_value.toLocaleString()}</span></div>
            <div class="risk-metric"><span class="risk-label">Total P&L</span><span class="risk-value ${pnlCls}">${s.total_pnl >= 0 ? '+' : ''}$${s.total_pnl.toLocaleString()}</span></div>
            <div class="risk-metric"><span class="risk-label">Return</span><span class="risk-value ${pnlCls}">${s.total_pnl_pct >= 0 ? '+' : ''}${s.total_pnl_pct}%</span></div>
            <div class="risk-metric"><span class="risk-label">Holdings</span><span class="risk-value">${s.num_holdings}</span></div>
            <div class="risk-metric"><span class="risk-label">Tickers</span><span class="risk-value">${s.num_tickers}</span></div>
        </div>`;
}

function renderPortfolioAllocation(alloc) {
    const el = document.getElementById('portfolio-allocation');
    if (!alloc || alloc.length === 0) { el.innerHTML = ''; return; }
    let html = '<div style="font-size:11px; color:var(--text-muted); text-transform:uppercase; margin:16px 0 8px;">Allocation</div><div class="alloc-bars">';
    const colors = ['#3b82f6', '#10b981', '#f59e0b', '#8b5cf6', '#06b6d4', '#f97316', '#ef4444', '#ec4899', '#14b8a6', '#a855f7'];
    alloc.forEach((a, i) => {
        const color = colors[i % colors.length];
        html += `<div class="alloc-item"><div class="alloc-bar" style="width:${Math.max(a.allocation_pct, 3)}%; background:${color}"></div><span class="alloc-label">${a.ticker} ${a.allocation_pct}%</span></div>`;
    });
    html += '</div>';
    el.innerHTML = html;
}

function renderPortfolioHoldings(holdings) {
    const el = document.getElementById('portfolio-holdings');
    if (!holdings || holdings.length === 0) { el.innerHTML = ''; return; }
    let html = '<div class="table-scroll"><table class="scanner-table"><thead><tr><th>Ticker</th><th>Shares</th><th>Cost Basis</th><th>Current</th><th>Value</th><th>P&L</th><th>Return</th><th>Date</th><th></th></tr></thead><tbody>';
    holdings.forEach(h => {
        const pnlCls = (h.pnl || 0) >= 0 ? 'text-green' : 'text-red';
        html += `<tr>
            <td class="ticker-cell" onclick="quickAnalyze('${h.ticker}')">${h.ticker}</td>
            <td>${h.shares}</td><td>$${h.cost_basis}</td><td>$${h.current_price || 'N/A'}</td>
            <td>$${h.current_value || 'N/A'}</td><td class="${pnlCls}">${h.pnl != null ? (h.pnl >= 0 ? '+' : '') + '$' + h.pnl : 'N/A'}</td>
            <td class="${pnlCls}">${h.pnl_pct != null ? (h.pnl_pct >= 0 ? '+' : '') + h.pnl_pct + '%' : 'N/A'}</td>
            <td style="font-size:12px">${h.purchase_date}</td>
            <td><button class="remove-btn" onclick="removePortfolioHolding(${h.id})">Remove</button></td>
        </tr>`;
    });
    html += '</tbody></table></div>';
    el.innerHTML = html;
}

async function addPortfolioHolding() {
    const ticker = document.getElementById('pf-ticker').value.trim().toUpperCase();
    const shares = parseFloat(document.getElementById('pf-shares').value);
    const cost = parseFloat(document.getElementById('pf-cost').value);
    const date = document.getElementById('pf-date').value;
    if (!ticker || !shares || !cost) { showNotification('Fill in ticker, shares, and cost basis', 'error'); return; }
    try {
        const resp = await fetch('/api/portfolio/add', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ ticker, shares, cost_basis: cost, purchase_date: date || undefined }) });
        const data = await resp.json();
        if (data.success) {
            showNotification(data.message, 'success');
            document.getElementById('pf-ticker').value = '';
            document.getElementById('pf-shares').value = '';
            document.getElementById('pf-cost').value = '';
            loadPortfolio();
        } else { showNotification(data.error, 'error'); }
    } catch (err) { showNotification(err.message, 'error'); }
}

async function removePortfolioHolding(id) {
    try {
        const resp = await fetch('/api/portfolio/remove', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ id }) });
        const data = await resp.json();
        if (data.success) { showNotification('Holding removed', 'success'); loadPortfolio(); }
    } catch (err) { showNotification(err.message, 'error'); }
}

async function loadPortfolioCorrelation() {
    const el = document.getElementById('portfolio-correlation');
    el.innerHTML = '<div class="placeholder-card">Calculating correlation matrix...</div>';
    try {
        const resp = await fetch('/api/portfolio/correlation');
        const data = await resp.json();
        if (!data.available) { el.innerHTML = `<div class="text-muted">${data.error}</div>`; return; }
        let html = `<div style="margin:16px 0 8px; font-size:11px; color:var(--text-muted); text-transform:uppercase;">Correlation Matrix — Diversification Score: <span class="text-bold">${data.diversification_score}/100</span></div>`;
        html += '<div class="table-scroll"><table class="scanner-table"><thead><tr><th></th>';
        data.tickers.forEach(t => { html += `<th>${t}</th>`; });
        html += '</tr></thead><tbody>';
        data.matrix.forEach(row => {
            html += `<tr><td class="text-bold">${row.ticker}</td>`;
            data.tickers.forEach(t => {
                const val = row.correlations[t];
                const bg = val > 0.7 ? 'rgba(239,68,68,0.2)' : val < -0.3 ? 'rgba(16,185,129,0.2)' : '';
                html += `<td style="background:${bg}; text-align:center">${val}</td>`;
            });
            html += '</tr>';
        });
        html += '</tbody></table></div>';
        if (data.high_correlations.length > 0) {
            html += '<div style="margin-top:12px">';
            data.high_correlations.forEach(h => { html += `<div class="signal-item"><span class="signal-badge ${h.correlation > 0 ? 'negative' : 'positive'}">${h.correlation}</span><div><div class="signal-indicator">${h.pair}</div><div class="signal-reason">${h.note}</div></div></div>`; });
            html += '</div>';
        }
        el.innerHTML = html;
    } catch (err) { el.innerHTML = `<div class="text-muted">Error: ${err.message}</div>`; }
}

// ===== Alerts (NEW) =====
async function loadAlerts() {
    try {
        const [alertsResp, checkResp] = await Promise.all([fetch('/api/alerts'), fetch('/api/alerts/check')]);
        const alertsData = await alertsResp.json();
        const checkData = await checkResp.json();

        // Show triggered alerts
        const trigEl = document.getElementById('alerts-triggered');
        if (checkData.triggered && checkData.triggered.length > 0) {
            let html = '<div style="font-size:11px; color:var(--text-muted); text-transform:uppercase; margin-bottom:8px;">Triggered Alerts</div>';
            checkData.triggered.forEach(t => {
                html += `<div class="signal-item"><span class="signal-badge sell">TRIGGERED</span><div><div class="signal-indicator">${t.ticker} — $${t.current_price} (${t.pct_change >= 0 ? '+' : ''}${t.pct_change}%)</div><div class="signal-reason">${t.alert_type}: target ${t.target_value} | ${t.triggered_at}</div></div></div>`;
            });
            trigEl.innerHTML = html;
            showNotification(`${checkData.triggered.length} alert(s) triggered!`, 'warning');
        } else { trigEl.innerHTML = ''; }

        // Show all alerts
        const el = document.getElementById('alerts-list');
        const alerts = alertsData.alerts || [];
        if (alerts.length === 0) { el.innerHTML = '<div class="placeholder-card">No alerts set. Create one above.</div>'; return; }
        let html = '<table class="scanner-table"><thead><tr><th>Ticker</th><th>Type</th><th>Target</th><th>Status</th><th>Created</th><th></th></tr></thead><tbody>';
        alerts.forEach(a => {
            const statusCls = a.triggered ? 'text-yellow' : a.active ? 'text-green' : 'text-muted';
            const statusText = a.triggered ? 'Triggered' : a.active ? 'Active' : 'Inactive';
            html += `<tr><td class="ticker-cell" onclick="quickAnalyze('${a.ticker}')">${a.ticker}</td><td>${a.alert_type}</td><td>${a.target_value}</td><td class="${statusCls}">${statusText}</td><td style="font-size:12px">${a.created_at}</td><td><button class="remove-btn" onclick="deleteAlertUI(${a.id})">Delete</button></td></tr>`;
        });
        html += '</tbody></table>';
        el.innerHTML = html;
    } catch (err) { console.error('Alerts load failed:', err); }
}

async function addAlertUI() {
    const ticker = document.getElementById('alert-ticker').value.trim().toUpperCase();
    const type = document.getElementById('alert-type').value;
    const target = parseFloat(document.getElementById('alert-target').value);
    if (!ticker || !target) { showNotification('Fill in ticker and target value', 'error'); return; }
    try {
        const resp = await fetch('/api/alerts/add', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ ticker, alert_type: type, target_value: target, condition: type.includes('above') ? 'above' : 'below' }) });
        const data = await resp.json();
        if (data.success) { showNotification(data.message, 'success'); document.getElementById('alert-ticker').value = ''; document.getElementById('alert-target').value = ''; loadAlerts(); }
        else { showNotification(data.error, 'error'); }
    } catch (err) { showNotification(err.message, 'error'); }
}

async function deleteAlertUI(id) {
    try {
        await fetch('/api/alerts/delete', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ id }) });
        showNotification('Alert deleted', 'success');
        loadAlerts();
    } catch (err) { showNotification(err.message, 'error'); }
}

// ===== Real-Time Price Stream (SSE) =====
function toggleLivePrices() {
    if (sseSource) {
        sseSource.close();
        sseSource = null;
        document.getElementById('live-btn-text').textContent = 'Start Live Prices';
        document.getElementById('live-indicator').style.display = 'none';
        return;
    }
    const watchlist = getWatchlist();
    if (watchlist.length === 0) { showNotification('Add stocks to watchlist first', 'error'); return; }
    const tickers = watchlist.slice(0, 10).join(',');
    sseSource = new EventSource(`/api/stream/prices?tickers=${tickers}`);
    sseSource.onmessage = (event) => {
        try {
            const updates = JSON.parse(event.data);
            updates.forEach(u => {
                const el = document.getElementById(`wl-live-${u.ticker}`);
                if (el) {
                    const cls = u.change >= 0 ? 'text-green' : 'text-red';
                    el.innerHTML = `<span class="${cls}">$${u.price} (${u.change >= 0 ? '+' : ''}${u.change}%)</span>`;
                }
            });
        } catch (e) { console.error('SSE parse error:', e); }
    };
    sseSource.onerror = () => { sseSource.close(); sseSource = null; document.getElementById('live-btn-text').textContent = 'Start Live Prices'; document.getElementById('live-indicator').style.display = 'none'; };
    document.getElementById('live-btn-text').textContent = 'Stop Live Prices';
    document.getElementById('live-indicator').style.display = 'flex';
}

// ===== Morning Briefing =====
async function loadMorningBriefing() {
    try {
        const watchlist = getWatchlist();
        const wlParam = watchlist.length > 0 ? `?watchlist=${watchlist.join(',')}` : '';
        const resp = await fetch(`/api/morning-briefing${wlParam}`);
        const data = await resp.json();
        const el = document.getElementById('morning-briefing');
        let html = `<div class="briefing-header"><div><h2 class="briefing-title">Morning Briefing</h2><span class="briefing-time">${data.timestamp} &middot; Market: ${data.market_status}</span></div><div class="briefing-summary">${data.summary || ''}</div></div>`;
        if (data.overnight_moves && data.overnight_moves.length > 0) {
            html += '<div class="briefing-indices">';
            data.overnight_moves.forEach(m => { html += `<div class="briefing-idx ${m.change >= 0 ? 'up' : 'down'}"><span class="idx-name">${m.name}</span><span class="idx-price">${m.price.toLocaleString()}</span><span class="idx-change">${m.change >= 0 ? '+' : ''}${m.change}%</span></div>`; });
            html += '</div>';
        }
        html += '<div class="briefing-movers">';
        if (data.top_movers.gainers.length > 0) { html += '<div class="movers-col"><div class="movers-label text-green">Top Gainers</div>'; data.top_movers.gainers.forEach(m => { html += `<div class="mover-item" onclick="quickAnalyze('${m.ticker}')"><span class="mover-ticker">${m.ticker}</span><span class="text-green">+${m.change}%</span></div>`; }); html += '</div>'; }
        if (data.top_movers.losers.length > 0) { html += '<div class="movers-col"><div class="movers-label text-red">Top Losers</div>'; data.top_movers.losers.forEach(m => { html += `<div class="mover-item" onclick="quickAnalyze('${m.ticker}')"><span class="mover-ticker">${m.ticker}</span><span class="text-red">${m.change}%</span></div>`; }); html += '</div>'; }
        html += '</div>';
        if (data.watchlist_alerts && data.watchlist_alerts.length > 0) {
            const bigMovers = data.watchlist_alerts.filter(w => Math.abs(w.change) > 2);
            if (bigMovers.length > 0) { html += '<div class="briefing-alerts"><div class="movers-label">Watchlist Alerts</div>'; bigMovers.forEach(w => { html += `<span class="alert-tag ${w.change >= 0 ? 'text-green' : 'text-red'}" onclick="quickAnalyze('${w.ticker}')">${w.ticker} ${w.change >= 0 ? '+' : ''}${w.change}%</span>`; }); html += '</div>'; }
        }
        el.innerHTML = html;
    } catch (err) { console.error('Briefing failed:', err); }
}

// ===== Fear & Greed Gauge =====
async function loadFearGreed() {
    try {
        const resp = await fetch('/api/fear-greed');
        const data = await resp.json();
        const el = document.getElementById('fear-greed-widget');
        const score = data.score;
        const color = score >= 60 ? 'var(--green)' : score >= 40 ? 'var(--yellow)' : 'var(--red)';
        const bgColor = score >= 60 ? 'var(--green-soft)' : score >= 40 ? 'var(--yellow-soft)' : 'var(--red-soft)';
        let html = `<div class="fg-card" style="border-color:${color}; background:${bgColor}"><div class="fg-header"><span class="fg-title">Fear & Greed</span><span class="fg-label" style="color:${color}">${data.label}</span></div><div class="fg-score-container"><div class="fg-score" style="color:${color}">${score}</div><div class="fg-bar-track"><div class="fg-bar-fill" style="width:${score}%; background:${color}"></div></div><div class="fg-bar-labels"><span>Extreme Fear</span><span>Extreme Greed</span></div></div><div class="fg-desc">${data.description}</div><div class="fg-components">`;
        (data.components || []).forEach(c => { html += `<div class="fg-comp"><span>${c.name}</span><span class="${c.score >= 60 ? 'text-green' : c.score >= 40 ? 'text-yellow' : 'text-red'}" style="font-weight:700">${c.score}</span><span class="text-muted">${c.detail}</span></div>`; });
        html += '</div></div>';
        el.innerHTML = html;
    } catch (err) { console.error('Fear/Greed failed:', err); }
}

// ===== Economic Calendar =====
async function loadEconCalendar() {
    try {
        const resp = await fetch('/api/economic-calendar');
        const data = await resp.json();
        const el = document.getElementById('econ-calendar');
        if (!data.events || data.events.length === 0) { el.innerHTML = '<div class="text-muted">No upcoming events.</div>'; return; }
        let html = '<div class="econ-events">';
        data.events.forEach(e => {
            const urgCls = e.urgency === 'TODAY' ? 'critical' : e.urgency === 'TOMORROW' ? 'warning' : e.urgency === 'THIS WEEK' ? 'info' : '';
            const impactCls = e.impact === 'HIGH' ? 'bg-red' : 'bg-yellow';
            html += `<div class="econ-event ${urgCls}"><div class="econ-date">${e.date}<span class="econ-urgency">${e.urgency}</span></div><div class="econ-info"><span class="econ-name">${e.event}</span><span class="metric-rating ${impactCls}" style="font-size:10px">${e.impact}</span></div><div class="econ-desc">${e.description}</div></div>`;
        });
        html += '</div>';
        el.innerHTML = html;
    } catch (err) { console.error('Calendar failed:', err); }
}

// ===== Unusual Volume =====
async function loadUnusualVolume() {
    const el = document.getElementById('unusual-volume-data');
    el.innerHTML = '<div class="placeholder-card">Scanning for unusual volume...</div>';
    try {
        const resp = await fetch('/api/unusual-volume');
        const data = await resp.json();
        if (!data.results || data.results.length === 0) { el.innerHTML = '<div class="text-muted">No unusual volume detected today.</div>'; return; }
        let html = '';
        data.results.forEach(r => {
            html += `<div class="signal-item"><span class="signal-badge ${r.signal === 'ACCUMULATION' ? 'positive' : 'negative'}">${r.vol_ratio}x</span><div><div class="signal-indicator" style="cursor:pointer" onclick="quickAnalyze('${r.ticker}')">${r.ticker} <span class="${r.change >= 0 ? 'text-green' : 'text-red'}">${r.change >= 0 ? '+' : ''}${r.change}%</span> — $${r.price}</div><div class="signal-reason">${r.note}</div></div></div>`;
        });
        el.innerHTML = html;
    } catch (err) { el.innerHTML = `<div class="text-muted">Error: ${err.message}</div>`; }
}

// ===== Breakouts =====
async function loadBreakouts() {
    const el = document.getElementById('breakout-data');
    el.innerHTML = '<div class="placeholder-card">Scanning for breakouts...</div>';
    try {
        const resp = await fetch('/api/breakouts');
        const data = await resp.json();
        let html = '';
        if (data.breakouts && data.breakouts.length > 0) {
            html += '<div class="movers-label text-green" style="margin-bottom:8px">Near 52-Week Highs</div>';
            data.breakouts.slice(0, 5).forEach(r => { html += `<div class="signal-item"><span class="signal-badge buy">${r.signal}</span><div><div class="signal-indicator" style="cursor:pointer" onclick="quickAnalyze('${r.ticker}')">${r.ticker} — $${r.price}</div><div class="signal-reason">${r.note}</div></div></div>`; });
        }
        if (data.near_lows && data.near_lows.length > 0) {
            html += '<div class="movers-label text-red" style="margin:16px 0 8px">Near 52-Week Lows</div>';
            data.near_lows.slice(0, 5).forEach(r => { html += `<div class="signal-item"><span class="signal-badge sell">${r.signal}</span><div><div class="signal-indicator" style="cursor:pointer" onclick="quickAnalyze('${r.ticker}')">${r.ticker} — $${r.price}</div><div class="signal-reason">${r.note}</div></div></div>`; });
        }
        el.innerHTML = html || '<div class="text-muted">No breakouts detected.</div>';
    } catch (err) { el.innerHTML = `<div class="text-muted">Error: ${err.message}</div>`; }
}

// ===== Market Overview =====
async function loadMarketOverview() {
    try {
        const resp = await fetch('/api/market-overview');
        const data = await resp.json();
        if (data.error) return;
        if (data.market_regime) {
            const regime = data.market_regime;
            const regimeBanner = document.getElementById('regime-banner');
            regimeBanner.style.display = 'flex';
            regimeBanner.className = `regime-banner ${regime.regime === 'BULL' ? 'bull' : regime.regime === 'BEAR' ? 'bear' : 'sideways'}`;
            regimeBanner.innerHTML = `<span class="regime-label">${regime.regime} MARKET</span><span class="regime-desc">${regime.description}</span><span class="regime-stats">SPY: $${regime.spy_price || ''} | vs 50-SMA: ${regime.spy_vs_sma50 || 0}% | 1M: ${regime.spy_1m_return || 0}%</span>`;
        }
        const indEl = document.getElementById('market-indicators');
        let indHtml = '';
        const indicatorOrder = ['sp_500', 'nasdaq', 'dow_jones', 'russell_2000', 'vix', 'treasury_10y'];
        const names = { 'sp_500': 'S&P 500', 'nasdaq': 'NASDAQ', 'dow_jones': 'Dow Jones', 'russell_2000': 'Russell 2000', 'vix': 'VIX', 'treasury_10y': '10Y Treasury' };
        indicatorOrder.forEach(key => {
            const ind = data.indicators[key];
            if (!ind) return;
            const changeColor = (ind.change_1m || 0) >= 0 ? 'text-green' : 'text-red';
            const changeStr = ind.change_1m !== undefined ? `${ind.change_1m >= 0 ? '+' : ''}${ind.change_1m}% (1M)` : ind.status;
            indHtml += `<div class="indicator-card"><div class="label">${names[key] || key}</div><div class="value">${typeof ind.value === 'number' && ind.value > 100 ? ind.value.toLocaleString() : ind.value}</div><div class="change ${changeColor}">${changeStr}</div></div>`;
        });
        indEl.innerHTML = indHtml || '<div class="placeholder-card">Market data unavailable</div>';
        const macroEl = document.getElementById('macro-factors');
        let macroHtml = '';
        (data.macro_factors || []).forEach(f => {
            const statusCls = f.status.includes('HIGH') || f.status.includes('ELEVATED') ? 'bg-red' : f.status.includes('EASING') || f.status.includes('FAVORABLE') ? 'bg-green' : 'bg-yellow';
            const dots = Array.from({length: 10}, (_, i) => `<span class="severity-dot ${i < f.severity ? 'active' : ''} ${i < f.severity ? (f.severity >= 8 ? 'high' : f.severity >= 5 ? 'medium' : '') : ''}"></span>`).join('');
            macroHtml += `<div class="macro-card"><div class="macro-title">${f.factor}<span class="macro-status ${statusCls}">${f.status}</span></div><div class="macro-desc">${f.description}</div><div class="macro-severity">${dots}</div></div>`;
        });
        macroEl.innerHTML = macroHtml || '<div class="placeholder-card">Macro data unavailable</div>';
    } catch (err) { console.error('Market overview failed:', err); }
}

// ===== Scanner =====
async function runScanner() {
    const el = document.getElementById('scanner-results');
    el.innerHTML = '<div class="placeholder-card">Scanning stocks... this may take a minute...</div>';
    try {
        const resp = await fetch('/api/quick-scan');
        const data = await resp.json();
        if (data.error) { el.innerHTML = `<div class="placeholder-card">Error: ${data.error}</div>`; return; }
        let html = '<div class="table-scroll"><table class="scanner-table"><thead><tr><th>#</th><th>Ticker</th><th>Name</th><th>Price</th><th>1M Ret</th><th>Sector</th><th>Action</th><th>Score</th><th>Technical</th><th>Vol</th><th>Max DD</th></tr></thead><tbody>';
        data.results.forEach((r, i) => {
            const actionCls = r.action.includes('BUY') ? 'buy' : r.action.includes('SELL') ? 'sell' : 'hold';
            const techCls = r.technical_signal.includes('BUY') ? 'buy' : r.technical_signal.includes('SELL') ? 'sell' : 'hold';
            html += `<tr><td>${i + 1}</td><td class="ticker-cell" onclick="quickAnalyze('${r.ticker}')">${r.ticker}</td><td>${r.name}</td><td>$${r.price.toFixed(2)}</td><td class="${r.return_1m >= 0 ? 'text-green' : 'text-red'}">${r.return_1m > 0 ? '+' : ''}${r.return_1m}%</td><td>${r.sector}</td><td><span class="signal-badge ${actionCls}">${r.action}</span></td><td class="text-bold">${r.composite_score}</td><td><span class="signal-badge ${techCls}">${r.technical_signal}</span></td><td>${r.volatility}%</td><td class="text-red">${r.max_drawdown}%</td></tr>`;
        });
        html += '</tbody></table></div>';
        html += `<div style="margin-top:12px; font-size:12px; color:var(--text-muted)">Scanned ${data.scanned} stocks at ${data.timestamp}</div>`;
        el.innerHTML = html;
    } catch (err) { el.innerHTML = `<div class="placeholder-card">Error: ${err.message}</div>`; }
}

// ===== Budget Scanner =====
function setBudgetRange(min, max, budget) {
    document.getElementById('budget-min-price').value = min;
    document.getElementById('budget-max-price').value = max;
    document.getElementById('budget-amount').value = budget;
    runBudgetScan();
}

async function runBudgetScan() {
    const budget = document.getElementById('budget-amount').value;
    const minPrice = document.getElementById('budget-min-price').value;
    const maxPrice = document.getElementById('budget-max-price').value;
    const el = document.getElementById('budget-results');
    el.innerHTML = `<div class="placeholder-card">Scanning 80+ stocks in the $${minPrice}-$${maxPrice} range with $${budget} budget...</div>`;
    try {
        const resp = await fetch(`/api/budget-scan?min_price=${minPrice}&max_price=${maxPrice}&budget=${budget}`);
        const data = await resp.json();
        if (data.error) { el.innerHTML = `<div class="placeholder-card">Error: ${data.error}</div>`; return; }
        if (!data.results || data.results.length === 0) { el.innerHTML = '<div class="placeholder-card">No stocks found. Try widening your range.</div>'; return; }
        let html = `<div class="budget-summary"><span>Found <strong>${data.total_found}</strong> stocks in range</span><span>Scanned ${data.total_scanned} total</span><span>Showing top ${data.results.length} picks</span><span>Budget: <strong>$${parseFloat(budget).toLocaleString()}</strong></span></div>
            <div class="table-scroll"><table class="scanner-table budget-table"><thead><tr><th>#</th><th>Ticker</th><th>Name</th><th>Price</th><th>Shares</th><th>Invested</th><th>Signal</th><th>Upside</th><th>Est. Profit</th><th>Est. Loss</th><th>R:R</th><th>1M Ret</th><th>Vol</th></tr></thead><tbody>`;
        data.results.forEach((r, i) => {
            const actionCls = r.action.includes('BUY') ? 'buy' : r.action.includes('SELL') ? 'sell' : 'hold';
            html += `<tr><td>${i + 1}</td><td class="ticker-cell" onclick="quickAnalyze('${r.ticker}')">${r.ticker}</td><td>${r.name}</td><td>$${r.price.toFixed(2)}</td><td class="text-bold">${r.shares_can_buy}</td><td>$${r.total_invested.toFixed(0)}</td><td><span class="signal-badge ${actionCls}">${r.action}</span></td><td class="text-green">${r.upside_pct > 0 ? '+' : ''}${r.upside_pct}%</td><td class="${r.estimated_profit >= 0 ? 'text-green' : 'text-red'}" style="font-weight:700">${r.estimated_profit >= 0 ? '+' : ''}$${r.estimated_profit.toFixed(0)}</td><td class="text-red">-$${r.estimated_loss.toFixed(0)}</td><td class="${r.risk_reward >= 2 ? 'text-green' : r.risk_reward >= 1 ? 'text-yellow' : 'text-red'}" style="font-weight:700">${r.risk_reward}:1</td><td class="${r.return_1m >= 0 ? 'text-green' : 'text-red'}">${r.return_1m > 0 ? '+' : ''}${r.return_1m}%</td><td>${r.volatility}%</td></tr>
            <tr class="budget-detail-row"><td colspan="13"><div class="budget-detail"><span>Sector: ${r.sector}</span><span>Target: $${r.upside_target || 'N/A'}</span><span>Stop Loss: $${r.stop_loss_price || 'N/A'}${r.stop_loss_amount ? ` (-$${r.stop_loss_amount})` : ''}</span><span>3M: ${r.return_3m > 0 ? '+' : ''}${r.return_3m}%</span><span>Tech: ${r.technical_signal}</span><span>Fund: ${r.fundamental_signal}</span></div></td></tr>`;
        });
        html += '</tbody></table></div>';
        el.innerHTML = html;
    } catch (err) { el.innerHTML = `<div class="placeholder-card">Error: ${err.message}</div>`; }
}

// ===== Heatmap =====
async function loadHeatmap() {
    const el = document.getElementById('heatmap-container');
    el.innerHTML = '<div class="placeholder-card">Loading heatmap...</div>';
    try {
        const resp = await fetch('/api/heatmap');
        const data = await resp.json();
        let html = '';
        for (const [sector, stocks] of Object.entries(data.heatmap)) {
            html += `<div class="heatmap-sector"><h3 class="heatmap-sector-title">${sector}</h3><div class="heatmap-grid">`;
            stocks.forEach(s => {
                const intensity = Math.min(Math.abs(s.change), 5) / 5;
                const bg = s.change >= 0 ? `rgba(16, 185, 129, ${0.15 + intensity * 0.55})` : `rgba(239, 68, 68, ${0.15 + intensity * 0.55})`;
                html += `<div class="heatmap-cell" style="background:${bg}" onclick="quickAnalyze('${s.ticker}')"><div class="heatmap-ticker">${s.ticker}</div><div class="heatmap-change">${s.change >= 0 ? '+' : ''}${s.change.toFixed(2)}%</div><div class="heatmap-price">$${s.price.toFixed(2)}</div></div>`;
            });
            html += '</div></div>';
        }
        el.innerHTML = html;
    } catch (err) { el.innerHTML = `<div class="placeholder-card">Error: ${err.message}</div>`; }
}

// ===== Sectors =====
async function loadSectors() {
    const el = document.getElementById('sector-data');
    el.innerHTML = '<div class="placeholder-card">Loading sector data...</div>';
    try {
        const resp = await fetch('/api/trending-sectors');
        const data = await resp.json();
        let html = '<div class="table-scroll"><table class="sector-table"><thead><tr><th>Sector</th><th>ETF</th><th>Price</th><th>1 Week</th><th>1 Month</th><th>3 Months</th><th>Volume</th></tr></thead><tbody>';
        data.sectors.forEach(s => {
            html += `<tr><td class="text-bold">${s.sector}</td><td>${s.etf}</td><td>$${s.price.toFixed(2)}</td><td class="${s.change_1w >= 0 ? 'text-green' : 'text-red'}">${s.change_1w >= 0 ? '+' : ''}${s.change_1w}%</td><td class="${s.change_1m >= 0 ? 'text-green' : 'text-red'}">${s.change_1m >= 0 ? '+' : ''}${s.change_1m}%</td><td class="${s.change_3m >= 0 ? 'text-green' : 'text-red'}">${s.change_3m >= 0 ? '+' : ''}${s.change_3m}%</td><td class="${s.volume_trend === 'RISING' ? 'text-green' : s.volume_trend === 'FALLING' ? 'text-red' : 'text-muted'}">${s.volume_trend}</td></tr>`;
        });
        html += '</tbody></table></div>';
        el.innerHTML = html;
    } catch (err) { el.innerHTML = `<div class="placeholder-card">Error: ${err.message}</div>`; }
}

// ===== Compare =====
async function compareStocks() {
    const tickers = document.getElementById('compare-tickers').value.trim();
    if (!tickers) return;
    const el = document.getElementById('compare-results');
    el.innerHTML = '<div class="placeholder-card">Comparing stocks...</div>';
    try {
        const resp = await fetch(`/api/compare?tickers=${encodeURIComponent(tickers)}`);
        const data = await resp.json();
        if (!data.comparisons || data.comparisons.length === 0) { el.innerHTML = '<div class="placeholder-card">No data found</div>'; return; }
        let html = '<div class="table-scroll"><table class="scanner-table"><thead><tr><th>Ticker</th><th>Name</th><th>Price</th><th>P/E</th><th>Beta</th><th>Div Yield</th><th>Rev Growth</th><th>Margin</th><th>Vol</th><th>Sharpe</th><th>Technical</th><th>Fundamental</th></tr></thead><tbody>';
        data.comparisons.forEach(c => {
            const techCls = c.technical_signal.includes('BUY') ? 'buy' : c.technical_signal.includes('SELL') ? 'sell' : 'hold';
            const fundCls = c.fundamental_signal.includes('BUY') ? 'buy' : c.fundamental_signal.includes('SELL') || c.fundamental_signal === 'UNDERPERFORM' ? 'sell' : 'hold';
            html += `<tr><td class="ticker-cell" onclick="quickAnalyze('${c.ticker}')">${c.ticker}</td><td>${c.name}</td><td>$${c.price.toFixed(2)}</td><td>${c.pe_ratio ? c.pe_ratio.toFixed(1) : 'N/A'}</td><td>${c.beta ? c.beta.toFixed(2) : 'N/A'}</td><td>${c.dividend_yield ? (c.dividend_yield * 100).toFixed(2) + '%' : 'N/A'}</td><td>${c.revenue_growth ? (c.revenue_growth * 100).toFixed(1) + '%' : 'N/A'}</td><td>${c.profit_margin ? (c.profit_margin * 100).toFixed(1) + '%' : 'N/A'}</td><td>${c.volatility}%</td><td class="${c.sharpe_ratio >= 1 ? 'text-green' : c.sharpe_ratio < 0 ? 'text-red' : ''}">${c.sharpe_ratio}</td><td><span class="signal-badge ${techCls}">${c.technical_signal}</span></td><td><span class="signal-badge ${fundCls}">${c.fundamental_signal}</span></td></tr>`;
        });
        html += '</tbody></table></div>';
        el.innerHTML = html;
    } catch (err) { el.innerHTML = `<div class="placeholder-card">Error: ${err.message}</div>`; }
}

// ===== Watchlist =====
function getWatchlist() { try { return JSON.parse(localStorage.getItem('stockpulse_watchlist') || '[]'); } catch { return []; } }
function saveWatchlist(list) { localStorage.setItem('stockpulse_watchlist', JSON.stringify(list)); }

function addToWatchlist(ticker) {
    if (!ticker) ticker = document.getElementById('watchlist-add-input')?.value?.trim()?.toUpperCase();
    if (!ticker) return;
    const list = getWatchlist();
    if (!list.includes(ticker)) { list.push(ticker); saveWatchlist(list); showNotification(`${ticker} added to watchlist`, 'success'); }
    if (document.getElementById('watchlist-add-input')) document.getElementById('watchlist-add-input').value = '';
    renderWatchlistUI();
}

function removeFromWatchlist(ticker) {
    saveWatchlist(getWatchlist().filter(t => t !== ticker));
    renderWatchlistUI();
}

function renderWatchlistUI() {
    const el = document.getElementById('watchlist-data');
    if (!el) return;
    const list = getWatchlist();
    if (list.length === 0) { el.innerHTML = '<div class="placeholder-card">Your watchlist is empty. Add tickers above or click "+ Watch" when analyzing a stock.</div>'; return; }
    el.innerHTML = `<table class="scanner-table"><thead><tr><th>Ticker</th><th>Live Price</th><th>Action</th></tr></thead><tbody>${list.map(t => `<tr><td class="ticker-cell" onclick="quickAnalyze('${t}')">${t}</td><td id="wl-live-${t}" class="text-muted">Click Refresh</td><td><button class="remove-btn" onclick="removeFromWatchlist('${t}')">Remove</button></td></tr>`).join('')}</tbody></table>`;
}

async function refreshWatchlist() {
    const list = getWatchlist();
    if (list.length === 0) return;
    try {
        const resp = await fetch(`/api/watchlist-scan?tickers=${list.join(',')}`);
        const data = await resp.json();
        if (data.watchlist) {
            const el = document.getElementById('watchlist-data');
            let html = '<div class="table-scroll"><table class="scanner-table"><thead><tr><th>Ticker</th><th>Name</th><th>Price</th><th>Change</th><th>Sector</th><th>Signal</th><th></th></tr></thead><tbody>';
            data.watchlist.forEach(w => {
                html += `<tr><td class="ticker-cell" onclick="quickAnalyze('${w.ticker}')">${w.ticker}</td><td>${w.name}</td><td>$${w.price.toFixed(2)}</td><td class="${w.change >= 0 ? 'text-green' : 'text-red'}">${w.change >= 0 ? '+' : ''}${w.change.toFixed(2)}%</td><td>${w.sector}</td><td><span class="signal-badge ${w.signal.includes('BUY') ? 'buy' : w.signal.includes('SELL') ? 'sell' : 'hold'}">${w.signal}</span></td><td><button class="remove-btn" onclick="removeFromWatchlist('${w.ticker}')">Remove</button></td></tr>`;
            });
            html += '</tbody></table></div>';
            el.innerHTML = html;
        }
    } catch (err) { console.error('Watchlist refresh failed:', err); }
}

// ===== Settings =====
async function changePasscode() {
    const oldPass = document.getElementById('old-passcode').value;
    const newPass = document.getElementById('new-passcode').value;
    const msgEl = document.getElementById('passcode-msg');
    if (!oldPass || !newPass) { msgEl.innerHTML = '<span class="text-red">Both fields are required.</span>'; return; }
    if (newPass.length < 6) { msgEl.innerHTML = '<span class="text-red">New passcode must be at least 6 characters.</span>'; return; }
    try {
        const formData = new FormData();
        formData.append('old_passcode', oldPass);
        formData.append('new_passcode', newPass);
        const resp = await fetch('/auth/change-passcode', { method: 'POST', body: formData });
        const data = await resp.json();
        if (data.success) { msgEl.innerHTML = '<span class="text-green">Passcode updated successfully.</span>'; document.getElementById('old-passcode').value = ''; document.getElementById('new-passcode').value = ''; }
        else { msgEl.innerHTML = `<span class="text-red">${data.error}</span>`; }
    } catch (err) { msgEl.innerHTML = `<span class="text-red">Error: ${err.message}</span>`; }
}

async function clearCache() {
    try {
        await fetch('/api/cache/clear', { method: 'POST' });
        showNotification('All caches cleared', 'success');
        loadCacheStats();
    } catch (err) { showNotification(err.message, 'error'); }
}

async function loadCacheStats() {
    try {
        const resp = await fetch('/api/cache/stats');
        const data = await resp.json();
        const el = document.getElementById('cache-stats');
        let html = '';
        for (const [name, stats] of Object.entries(data)) { html += `${name}: ${stats.size} items, ${stats.hit_rate} hit rate | `; }
        el.textContent = html;
    } catch (err) { /* ignore */ }
}

// ===== Chart Helpers =====
function chartOptions() {
    return {
        responsive: true, maintainAspectRatio: true,
        interaction: { intersect: false, mode: 'index' },
        plugins: { legend: { position: 'top', labels: { color: 'var(--text-secondary)', font: { size: 12 } } }, tooltip: { backgroundColor: 'var(--bg-card)', borderColor: 'var(--border)', borderWidth: 1, titleColor: 'var(--text-primary)', bodyColor: 'var(--text-secondary)' } },
        scales: { x: { ticks: { color: 'var(--text-muted)', maxTicksLimit: 12, font: { size: 11 } }, grid: { color: 'rgba(42, 53, 80, 0.3)' } }, y: { ticks: { color: 'var(--text-muted)', font: { size: 11 } }, grid: { color: 'rgba(42, 53, 80, 0.3)' } } }
    };
}

function rsiZonesPlugin() {
    return { id: 'rsiZones', beforeDraw(chart) {
        const { ctx, chartArea, scales } = chart; if (!chartArea) return; ctx.save();
        const y70 = scales.y.getPixelForValue(70), y100 = scales.y.getPixelForValue(100);
        ctx.fillStyle = 'rgba(239, 68, 68, 0.08)'; ctx.fillRect(chartArea.left, y100, chartArea.width, y70 - y100);
        const y30 = scales.y.getPixelForValue(30), y0 = scales.y.getPixelForValue(0);
        ctx.fillStyle = 'rgba(16, 185, 129, 0.08)'; ctx.fillRect(chartArea.left, y30, chartArea.width, y0 - y30);
        ctx.strokeStyle = 'rgba(239, 68, 68, 0.4)'; ctx.setLineDash([4, 4]); ctx.beginPath(); ctx.moveTo(chartArea.left, y70); ctx.lineTo(chartArea.right, y70); ctx.stroke();
        ctx.strokeStyle = 'rgba(16, 185, 129, 0.4)'; ctx.beginPath(); ctx.moveTo(chartArea.left, y30); ctx.lineTo(chartArea.right, y30); ctx.stroke(); ctx.restore();
    }};
}

function mfiZonesPlugin() {
    return { id: 'mfiZones', beforeDraw(chart) {
        const { ctx, chartArea, scales } = chart; if (!chartArea) return; ctx.save();
        ctx.fillStyle = 'rgba(239, 68, 68, 0.08)'; ctx.fillRect(chartArea.left, scales.y.getPixelForValue(100), chartArea.width, scales.y.getPixelForValue(80) - scales.y.getPixelForValue(100));
        ctx.fillStyle = 'rgba(16, 185, 129, 0.08)'; ctx.fillRect(chartArea.left, scales.y.getPixelForValue(20), chartArea.width, scales.y.getPixelForValue(0) - scales.y.getPixelForValue(20));
        ctx.strokeStyle = 'rgba(239, 68, 68, 0.4)'; ctx.setLineDash([4, 4]); ctx.beginPath(); ctx.moveTo(chartArea.left, scales.y.getPixelForValue(80)); ctx.lineTo(chartArea.right, scales.y.getPixelForValue(80)); ctx.stroke();
        ctx.strokeStyle = 'rgba(16, 185, 129, 0.4)'; ctx.beginPath(); ctx.moveTo(chartArea.left, scales.y.getPixelForValue(20)); ctx.lineTo(chartArea.right, scales.y.getPixelForValue(20)); ctx.stroke(); ctx.restore();
    }};
}

function escapeHtml(text) { const div = document.createElement('div'); div.textContent = text; return div.innerHTML; }

// ===== Init =====
document.addEventListener('DOMContentLoaded', () => {
    loadTheme();
    loadMorningBriefing();
    loadFearGreed();
    loadMarketOverview();
    loadEconCalendar();
    renderWatchlistUI();
    loadCacheStats();
});
