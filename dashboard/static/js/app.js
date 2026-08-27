class CryptoBot {
    constructor() {
        this.token = null;
        this.ws = null;
        this.chart = null;
        this.lineSeries = null;
        this.currentPage = 'dashboard';
        this.dataCache = {};
    }

    async init() {
        lucide.createIcons();
        this.checkAuth();
        this.setupEventListeners();
    }

    checkAuth() {
        // Simple check based on cookie presence (real validation happens on API call)
        if (document.cookie.includes('auth_token')) {
            this.showApp();
        } else {
            document.getElementById('login-screen').classList.remove('hidden');
        }
    }

    showApp() {
        document.getElementById('login-screen').classList.add('hidden');
        document.getElementById('app').classList.remove('hidden');
        this.connectWebSocket();
        this.navigate('dashboard');
        
        // Auto refresh data every 30s
        setInterval(() => this.refreshCurrentPage(), 30000);
    }

    async api(endpoint, options = {}) {
        const url = `/api${endpoint}`;
        const headers = {
            'Content-Type': 'application/json',
            ...options.headers
        };

        try {
            const response = await fetch(url, { ...options, headers });
            
            if (response.status === 401) {
                this.logout();
                throw new Error('Unauthorized');
            }
            
            const data = await response.json();
            if (!response.ok) throw new Error(data.detail || 'API Error');
            
            return data;
        } catch (error) {
            console.error(`API Error (${endpoint}):`, error);
            this.showNotification('Error', error.message, 'error');
            throw error;
        }
    }

    connectWebSocket() {
        const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
        this.ws = new WebSocket(`${protocol}//${window.location.host}/ws`);

        this.ws.onopen = () => console.log('WebSocket connected');
        
        this.ws.onmessage = (event) => {
            try {
                const data = JSON.parse(event.data);
                this.handleWsMessage(data);
            } catch (e) {
                console.error('WS Parse error', e);
            }
        };

        this.ws.onclose = () => {
            console.log('WebSocket disconnected. Reconnecting in 5s...');
            setTimeout(() => this.connectWebSocket(), 5000);
        };
    }

    handleWsMessage(data) {
        if (data.type === 'notification') {
            this.showNotification(data.title, data.message, 'info');
            document.getElementById('notif-badge').classList.remove('hidden');
        }
        // Handle other real-time updates based on currentPage
        if (data.type === 'trade_update' && this.currentPage === 'trades') {
            this.loadTrades();
        }
    }

    setupEventListeners() {
        // Login
        document.getElementById('login-form').addEventListener('submit', async (e) => {
            e.preventDefault();
            const pin = document.getElementById('pin-input').value;
            try {
                await this.api('/auth/login', {
                    method: 'POST',
                    body: JSON.stringify({ pin })
                });
                this.showApp();
            } catch (e) {
                document.getElementById('login-error').classList.remove('hidden');
            }
        });

        // Navigation
        document.querySelectorAll('.nav-btn').forEach(btn => {
            btn.addEventListener('click', () => this.navigate(btn.dataset.page));
        });

        // Tabs in Trades page
        document.querySelectorAll('.tab-btn').forEach(btn => {
            btn.addEventListener('click', (e) => {
                // UI updates
                document.querySelectorAll('.tab-btn').forEach(b => {
                    b.classList.remove('bg-dark', 'shadow', 'text-white');
                    b.classList.add('text-muted');
                });
                e.target.classList.remove('text-muted');
                e.target.classList.add('bg-dark', 'shadow', 'text-white');
                
                // Content updates
                document.querySelectorAll('.tab-content').forEach(c => c.classList.add('hidden'));
                document.getElementById(e.target.dataset.target).classList.remove('hidden');
            });
        });

        // Notifications Panel
        document.getElementById('btn-notifications').addEventListener('click', () => {
            document.getElementById('notification-panel').classList.remove('translate-x-full');
            document.getElementById('notif-badge').classList.add('hidden');
        });
        document.getElementById('btn-close-notifs').addEventListener('click', () => {
            document.getElementById('notification-panel').classList.add('translate-x-full');
        });

        // Settings Toggles
        document.getElementById('toggle-bot').addEventListener('change', async (e) => {
            const action = e.target.checked ? 'start' : 'stop';
            try {
                await this.api(`/bot/${action}`, { method: 'POST' });
                this.updateBotStatus();
            } catch (err) {
                e.target.checked = !e.target.checked; // revert
            }
        });

        // Guide Button
        const btnGuide = document.getElementById('btn-guide');
        if (btnGuide) {
            btnGuide.addEventListener('click', () => this.openGuide());
        }

        // Backtest Form
        const btForm = document.getElementById('backtest-form');
        if (btForm) {
            btForm.addEventListener('submit', async (e) => {
                e.preventDefault();
                const btn = document.getElementById('btn-run-backtest');
                const originalHtml = btn.innerHTML;
                btn.innerHTML = '<span>Menjalankan Simulasi...</span>';
                btn.disabled = true;

                try {
                    const pair = document.getElementById('bt-pair').value;
                    const timeframe = document.getElementById('bt-tf').value;
                    const balance = parseFloat(document.getElementById('bt-balance').value) || 10000;

                    const res = await this.api('/backtest/run', {
                        method: 'POST',
                        body: JSON.stringify({
                            pair,
                            timeframe,
                            start_date: '2025-01-01',
                            end_date: '2025-02-01',
                            balance
                        })
                    });

                    if (res && res.results) {
                        const r = res.results;
                        document.getElementById('bt-res-pair').textContent = pair;
                        document.getElementById('bt-winrate').textContent = `${r.win_rate.toFixed(1)}%`;
                        document.getElementById('bt-pnl').textContent = `${r.total_pnl >= 0 ? '+' : ''}${this.formatCurrency(r.total_pnl)} (${r.total_pnl_pct >= 0 ? '+' : ''}${r.total_pnl_pct.toFixed(2)}%)`;
                        document.getElementById('bt-pnl').className = `text-lg font-bold ${r.total_pnl >= 0 ? 'text-success' : 'text-danger'}`;
                        document.getElementById('bt-pf').textContent = r.profit_factor.toFixed(2);
                        document.getElementById('bt-dd').textContent = `${r.max_drawdown_pct.toFixed(2)}%`;
                        document.getElementById('bt-total-trades').textContent = r.total_trades;
                        document.getElementById('bt-wins').textContent = r.winning_trades;
                        document.getElementById('bt-losses').textContent = r.losing_trades;

                        document.getElementById('backtest-results').classList.remove('hidden');
                        this.showNotification('Backtest Selesai', `Win rate: ${r.win_rate.toFixed(1)}% | PnL: $${r.total_pnl.toFixed(2)}`, 'success');
                    }
                } catch (err) {
                    this.showNotification('Gagal', 'Terjadi kesalahan saat backtesting', 'error');
                } finally {
                    btn.innerHTML = originalHtml;
                    btn.disabled = false;
                    lucide.createIcons({root: btn});
                }
            });
        }
    }

    navigate(page) {
        // Update Nav UI
        document.querySelectorAll('.nav-btn').forEach(btn => {
            if (btn.dataset.page === page) {
                btn.classList.remove('text-muted');
                btn.classList.add('text-primary');
            } else {
                btn.classList.add('text-muted');
                btn.classList.remove('text-primary');
            }
        });

        // Update Pages
        document.querySelectorAll('.page-content').forEach(p => p.classList.add('hidden'));
        document.getElementById(`page-${page}`).classList.remove('hidden');
        
        this.currentPage = page;
        this.refreshCurrentPage();
    }

    refreshCurrentPage() {
        this.updateBotStatus();
        switch(this.currentPage) {
            case 'dashboard': this.loadDashboard(); break;
            case 'trades': this.loadTrades(); break;
            case 'signals': this.loadSignals(); break;
            case 'settings': this.loadSettings(); break;
        }
    }

    async updateBotStatus() {
        try {
            const status = await this.api('/bot/status');
            const dot = document.querySelector('#bot-status-badge .status-dot');
            const text = document.querySelector('#bot-status-badge .status-text');
            
            if (status.is_running) {
                dot.className = 'w-2 h-2 rounded-full status-dot active';
                text.textContent = 'Running';
            } else {
                dot.className = 'w-2 h-2 rounded-full status-dot inactive';
                text.textContent = 'Stopped';
            }
            
            const toggle = document.getElementById('toggle-bot');
            if (toggle) toggle.checked = status.is_running;
            
        } catch (e) {
            console.error('Failed to get bot status', e);
        }
    }

    async loadDashboard() {
        try {
            const stats = await this.api('/dashboard/stats');
            
            document.getElementById('val-equity').textContent = this.formatCurrency(stats.total_equity);
            
            const pctEl = document.getElementById('val-daily-pct');
            pctEl.textContent = `${stats.daily_pnl_pct > 0 ? '+' : ''}${this.formatPercent(stats.daily_pnl_pct)}`;
            pctEl.className = `text-sm font-medium px-2 py-1 rounded ${stats.daily_pnl_pct >= 0 ? 'bg-success/10 text-success' : 'bg-danger/10 text-danger'}`;
            
            document.getElementById('val-daily-pnl').textContent = `${stats.daily_pnl > 0 ? '+' : ''}${this.formatCurrency(stats.daily_pnl)} Today`;
            
            document.getElementById('val-winrate').textContent = `${Math.round(stats.win_rate)}%`;
            document.getElementById('winrate-circle').setAttribute('stroke-dasharray', `${stats.win_rate}, 100`);
            
            document.getElementById('val-total-trades').textContent = stats.total_trades;
            document.getElementById('val-open-trades').textContent = stats.open_trades_count;

            // Load Chart
            const curve = await this.api('/dashboard/equity-curve');
            this.renderChart(curve);
            
            // Load tiny signals
            const signals = await this.api('/signals/recent?limit=3');
            const signalsHtml = signals.map(s => this.createSignalCard(s, true)).join('');
            document.getElementById('recent-signals-list').innerHTML = signalsHtml || '<div class="text-muted text-sm text-center py-4">No recent signals</div>';
            lucide.createIcons();

        } catch (e) {
            console.error('Dashboard load failed', e);
        }
    }

    renderChart(data) {
        if (!this.chart) {
            const container = document.getElementById('equity-chart');
            this.chart = LightweightCharts.createChart(container, {
                layout: { background: { type: 'solid', color: 'transparent' }, textColor: '#9ca3af' },
                grid: { vertLines: { visible: false }, horzLines: { color: '#2a2d3a' } },
                rightPriceScale: { borderVisible: false },
                timeScale: { borderVisible: false, timeVisible: true },
                handleScroll: { mouseWheel: false, pressedMouseMove: false },
                handleScale: { axisPressedMouseMove: false, mouseWheel: false, pinch: false }
            });
            this.lineSeries = this.chart.addAreaSeries({
                lineColor: '#22c55e',
                topColor: 'rgba(34, 197, 94, 0.4)',
                bottomColor: 'rgba(34, 197, 94, 0.0)',
                lineWidth: 2,
            });
        }
        
        const formattedData = data.map(d => ({
            time: d.timestamp, 
            value: d.equity
        }));
        
        if (formattedData.length > 0) {
            this.lineSeries.setData(formattedData);
            this.chart.timeScale().fitContent();
        }
    }

    async loadTrades() {
        try {
            const [open, history] = await Promise.all([
                this.api('/trades/open'),
                this.api('/trades/history?limit=20')
            ]);

            // Render Open
            const openHtml = open.map(t => `
                <div class="bg-card rounded-xl p-4 border border-border">
                    <div class="flex justify-between items-center mb-3">
                        <div class="flex items-center gap-2">
                            <span class="font-bold">${t.pair}</span>
                            <span class="text-xs px-2 py-0.5 rounded ${t.side === 'BUY' ? 'bg-success/10 text-success' : 'bg-danger/10 text-danger'}">${t.side}</span>
                        </div>
                        <div class="text-right">
                            <div class="font-medium ${t.pnl >= 0 ? 'text-success' : 'text-danger'}">
                                ${t.pnl >= 0 ? '+' : ''}${this.formatCurrency(t.pnl)}
                            </div>
                            <div class="text-xs ${t.pnl_pct >= 0 ? 'text-success' : 'text-danger'}">
                                ${t.pnl_pct >= 0 ? '+' : ''}${this.formatPercent(t.pnl_pct)}
                            </div>
                        </div>
                    </div>
                    <div class="flex justify-between text-sm text-muted mb-4">
                        <div>Entry: ${t.entry_price}</div>
                        <div>Qty: ${t.quantity}</div>
                    </div>
                    <button onclick="app.closeTrade(${t.id})" class="w-full py-2 bg-dark hover:bg-border border border-border rounded-lg text-sm font-medium transition-colors">
                        Close Position
                    </button>
                </div>
            `).join('');
            document.getElementById('open-positions').innerHTML = openHtml || '<div class="text-muted text-sm text-center py-8">No open positions</div>';

            // Render History
            const histHtml = history.map(t => `
                <div class="bg-card rounded-xl p-3 border border-border flex justify-between items-center">
                    <div class="flex items-center gap-3">
                        <div class="w-8 h-8 rounded-full flex items-center justify-center ${t.side === 'BUY' ? 'bg-success/10 text-success' : 'bg-danger/10 text-danger'}">
                            <i data-lucide="${t.side === 'BUY' ? 'trending-up' : 'trending-down'}" class="w-4 h-4"></i>
                        </div>
                        <div>
                            <div class="font-semibold text-sm">${t.pair}</div>
                            <div class="text-xs text-muted">${this.timeAgo(t.exit_time * 1000)}</div>
                        </div>
                    </div>
                    <div class="text-right">
                        <div class="font-medium text-sm ${t.pnl >= 0 ? 'text-success' : 'text-danger'}">
                            ${t.pnl >= 0 ? '+' : ''}${this.formatCurrency(t.pnl)}
                        </div>
                        <div class="text-xs text-muted">Ex: ${t.exit_price}</div>
                    </div>
                </div>
            `).join('');
            document.getElementById('history-list').innerHTML = histHtml || '<div class="text-muted text-sm text-center py-8">No trade history</div>';
            
            lucide.createIcons();
        } catch (e) {
            console.error('Trades load failed', e);
        }
    }

    async closeTrade(id) {
        if(confirm('Are you sure you want to close this position?')) {
            try {
                await this.api(`/trades/${id}/close`, { method: 'POST' });
                this.showNotification('Success', 'Position closing initiated', 'success');
                this.loadTrades();
            } catch (e) {
                // handled by api()
            }
        }
    }

    async loadSignals() {
        try {
            const signals = await this.api('/signals/recent?limit=20');
            const html = signals.map(s => this.createSignalCard(s, false)).join('');
            document.getElementById('signals-list').innerHTML = html || '<div class="text-muted text-sm text-center py-8">No recent signals</div>';
            lucide.createIcons();
        } catch (e) {
            console.error('Signals load failed', e);
        }
    }

    createSignalCard(s, compact = false) {
        const isBuy = s.direction === 'BUY';
        const colorClass = isBuy ? 'text-success' : 'text-danger';
        const bgClass = isBuy ? 'bg-success/10' : 'bg-danger/10';
        const scorePct = s.score;
        
        if (compact) {
            return `
            <div class="bg-dark rounded-xl p-3 border border-border flex justify-between items-center">
                <div>
                    <div class="flex items-center gap-2">
                        <span class="font-semibold text-sm">${s.pair}</span>
                        <span class="text-[10px] px-1.5 py-0.5 rounded ${bgClass} ${colorClass}">${s.direction}</span>
                    </div>
                    <div class="text-xs text-muted mt-1">${this.timeAgo(s.created_at * 1000)} • ${s.timeframe}</div>
                </div>
                <div class="text-right">
                    <div class="text-sm font-bold ${scorePct > 70 ? 'text-success' : 'text-primary'}">${scorePct.toFixed(1)}</div>
                    <div class="text-[10px] text-muted">Score</div>
                </div>
            </div>`;
        }

        return `
        <div class="bg-card rounded-xl p-4 border border-border">
            <div class="flex justify-between items-start mb-4">
                <div>
                    <div class="flex items-center gap-2 mb-1">
                        <span class="font-bold text-lg">${s.pair}</span>
                        <span class="text-xs px-2 py-0.5 rounded ${bgClass} ${colorClass}">${s.direction}</span>
                        <span class="text-xs px-2 py-0.5 rounded bg-dark border border-border">${s.timeframe}</span>
                    </div>
                    <div class="text-xs text-muted">${new Date(s.created_at * 1000).toLocaleString()}</div>
                </div>
                <div class="text-right">
                    <div class="text-2xl font-bold">${scorePct.toFixed(1)}</div>
                    <div class="text-xs text-muted">Total Score</div>
                </div>
            </div>
            
            <div class="space-y-2 mt-4 pt-4 border-t border-border">
                ${this.createScoreBar('RSI', s.rsi_score)}
                ${this.createScoreBar('MACD', s.macd_score)}
                ${this.createScoreBar('Bollinger', s.bollinger_score)}
                ${this.createScoreBar('Harmonic', s.harmonic_score)}
                ${this.createScoreBar('Order Block', s.order_block_score)}
            </div>
        </div>`;
    }

    createScoreBar(label, score) {
        if (score === undefined || score === null) return '';
        // Normalize score 0-100 assuming it's -100 to 100 or 0 to 100.
        // Let's assume scores are 0-100 for display, or absolute strength.
        const width = Math.min(Math.max(Math.abs(score), 0), 100);
        return `
        <div>
            <div class="flex justify-between text-xs mb-1">
                <span class="text-muted">${label}</span>
                <span>${score.toFixed(1)}</span>
            </div>
            <div class="h-1.5 w-full bg-dark rounded-full overflow-hidden">
                <div class="h-full bg-primary rounded-full opacity-80" style="width: ${width}%"></div>
            </div>
        </div>`;
    }

    openGuide() {
        const modal = document.getElementById('guide-modal');
        if (modal) {
            modal.classList.remove('hidden');
            lucide.createIcons({root: modal});
        }
    }

    async switchMode(mode) {
        try {
            const res = await this.api('/settings/mode', {
                method: 'POST',
                body: JSON.stringify({ mode })
            });
            if (res && res.mode) {
                this.showNotification('Mode Diubah', `Mode trading sekarang: ${res.mode}`, 'success');
                this.updateModeUI(res.mode);
            }
        } catch (e) {
            this.showNotification('Gagal', 'Tidak dapat mengubah mode trading', 'error');
        }
    }

    updateModeUI(mode) {
        const valMode = document.getElementById('val-mode');
        if (valMode) valMode.textContent = mode;

        const btnPaper = document.getElementById('btn-set-paper');
        const btnLive = document.getElementById('btn-set-live');

        if (btnPaper && btnLive) {
            if (mode === 'PAPER') {
                btnPaper.className = 'py-2 px-3 rounded-lg text-xs font-semibold bg-primary text-white border border-primary/50 transition-all flex items-center justify-center gap-1';
                btnLive.className = 'py-2 px-3 rounded-lg text-xs font-semibold bg-dark text-muted hover:text-white border border-border transition-all flex items-center justify-center gap-1';
            } else {
                btnLive.className = 'py-2 px-3 rounded-lg text-xs font-semibold bg-danger text-white border border-danger/50 transition-all flex items-center justify-center gap-1';
                btnPaper.className = 'py-2 px-3 rounded-lg text-xs font-semibold bg-dark text-muted hover:text-white border border-border transition-all flex items-center justify-center gap-1';
            }
        }
    }

    async saveSettings() {
        const risk = parseFloat(document.getElementById('input-risk').value);
        const dd = parseFloat(document.getElementById('input-dd').value);
        const score = parseInt(document.getElementById('input-score').value);
        const tp = parseFloat(document.getElementById('input-tp').value);

        try {
            await this.api('/settings', {
                method: 'PUT',
                body: JSON.stringify({
                    max_risk_per_trade: risk,
                    max_drawdown: dd,
                    entry_score_threshold: score,
                    default_take_profit_rr: tp
                })
            });
            this.showNotification('Tersimpan', 'Parameter risiko berhasil diperbarui!', 'success');
        } catch (e) {
            this.showNotification('Error', 'Gagal menyimpan pengaturan', 'error');
        }
    }

    async loadSettings() {
        try {
            const settings = await this.api('/settings');
            this.updateModeUI(settings.trading_mode || 'PAPER');

            if (settings.max_risk_per_trade !== undefined) {
                const r = settings.max_risk_per_trade.toFixed(1);
                const el = document.getElementById('input-risk');
                if (el) { el.value = r; document.getElementById('lbl-risk').textContent = r + '%'; }
            }
            if (settings.max_drawdown !== undefined) {
                const d = settings.max_drawdown.toFixed(0);
                const el = document.getElementById('input-dd');
                if (el) { el.value = d; document.getElementById('lbl-dd').textContent = d + '%'; }
            }
            if (settings.entry_score_threshold !== undefined) {
                const el = document.getElementById('input-score');
                if (el) { el.value = settings.entry_score_threshold; document.getElementById('lbl-score').textContent = settings.entry_score_threshold; }
            }
            if (settings.default_take_profit_rr !== undefined) {
                const el = document.getElementById('input-tp');
                if (el) { el.value = settings.default_take_profit_rr.toFixed(1); document.getElementById('lbl-tp').textContent = '1:' + settings.default_take_profit_rr.toFixed(1); }
            }
        } catch (e) {
            console.error('Settings load failed', e);
        }
    }

    showNotification(title, message, type = 'info') {
        const container = document.getElementById('toast-container');
        const toast = document.createElement('div');
        
        let icon = 'info';
        let color = 'text-primary';
        if (type === 'success') { icon = 'check-circle'; color = 'text-success'; }
        if (type === 'error') { icon = 'alert-circle'; color = 'text-danger'; }

        toast.className = 'bg-card border border-border shadow-lg rounded-xl p-3 flex items-start gap-3 w-full max-w-sm animate-slide-up pointer-events-auto';
        toast.innerHTML = `
            <i data-lucide="${icon}" class="w-5 h-5 ${color} mt-0.5 shrink-0"></i>
            <div class="flex-1 min-w-0">
                <h4 class="text-sm font-semibold truncate">${title}</h4>
                <p class="text-xs text-muted mt-0.5 line-clamp-2">${message}</p>
            </div>
        `;
        
        container.appendChild(toast);
        lucide.createIcons({root: toast});
        
        setTimeout(() => {
            toast.style.opacity = '0';
            toast.style.transform = 'translateY(-10px)';
            toast.style.transition = 'all 0.3s ease';
            setTimeout(() => toast.remove(), 300);
        }, 4000);
    }

    logout() {
        document.cookie = "auth_token=; expires=Thu, 01 Jan 1970 00:00:00 UTC; path=/;";
        window.location.reload();
    }

    // Formatters
    formatCurrency(num) {
        return new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' }).format(num || 0);
    }
    formatPercent(num) {
        return (num || 0).toFixed(2) + '%';
    }
    timeAgo(timestamp) {
        const seconds = Math.floor((new Date() - new Date(timestamp)) / 1000);
        let interval = seconds / 31536000;
        if (interval > 1) return Math.floor(interval) + "y ago";
        interval = seconds / 2592000;
        if (interval > 1) return Math.floor(interval) + "mo ago";
        interval = seconds / 86400;
        if (interval > 1) return Math.floor(interval) + "d ago";
        interval = seconds / 3600;
        if (interval > 1) return Math.floor(interval) + "h ago";
        interval = seconds / 60;
        if (interval > 1) return Math.floor(interval) + "m ago";
        return Math.floor(seconds) + "s ago";
    }
}

// Init app
const app = new CryptoBot();
document.addEventListener('DOMContentLoaded', () => app.init());
