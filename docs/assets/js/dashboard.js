// Dashboard spending donut: click a category to see its subcategories, then click again for its transactions.
(function () {
    const panel = document.getElementById('spending-panel');
    const canvas = document.getElementById('spending-donut');
    if (!panel || !canvas) return;

    const tree = JSON.parse(document.getElementById('spending-tree').textContent);
    const period = JSON.parse(document.getElementById('spending-period').textContent);
    const transactionsUrl = panel.dataset.transactionsUrl;
    const mainCurrency = panel.dataset.mainCurrency || '';
    const currencySuffix = panel.dataset.currencySuffix === '1';
    const legend = panel.querySelector('[data-legend]');
    const backButton = panel.querySelector('[data-back]');
    const subtitle = panel.querySelector('[data-subtitle]');
    const centerValue = panel.querySelector('[data-center-value]');
    const centerLabel = panel.querySelector('[data-center-label]');

    let openGroup = null;

    function formatAmount(value) {
        return stashyMoney(value, mainCurrency, currencySuffix);
    }

    function palette() {
        return Array.from({ length: 8 }, function (_, i) {
            return stashyCssVar('--stashy-chart-' + (i + 1));
        });
    }

    function currentItems() {
        return openGroup ? openGroup.children : tree;
    }

    // Every slice is a real category: the tree counts only spending that has one.
    function transactionsLink(item) {
        const params = new URLSearchParams({ start: period.start, end: period.end, category: item.id });
        if (openGroup === null || item.with_subcategories) params.set('with_subcategories', '1');
        return transactionsUrl + '?' + params.toString();
    }

    function select(index) {
        const item = currentItems()[index];
        if (!item) return;
        if (openGroup === null && item.children && item.children.length > 1) {
            openGroup = item;
            render();
        } else {
            window.location.href = transactionsLink(item);
        }
    }

    const chart = new Chart(canvas, {
        type: 'doughnut',
        data: { labels: [], datasets: [{ data: [], backgroundColor: [], borderWidth: 3, hoverOffset: 6 }] },
        options: {
            maintainAspectRatio: false,
            cutout: '66%',
            plugins: {
                legend: { display: false },
                tooltip: {
                    callbacks: {
                        label: function (ctx) {
                            return ctx.label + ': ' + formatAmount(ctx.parsed);
                        },
                    },
                },
            },
        },
    });

    canvas.addEventListener('click', function (event) {
        const hits = chart.getElementsAtEventForMode(event, 'nearest', { intersect: true }, true);
        if (hits.length) select(hits[0].index);
    });

    // A category whose refunds outweigh its spending has a negative total. A donut can't draw a
    // negative wedge, so it gets none, but it stays in the legend with its minus amount, and
    // the centre total nets it (so it matches the Spending tile).
    function wedgeSize(item) {
        return Math.max(item.total, 0);
    }

    function legendItem(item, index, color, wedgeTotal) {
        const button = document.createElement('button');
        button.type = 'button';
        button.className = 'legend-item';
        button.addEventListener('click', function () { select(index); });

        const dot = document.createElement('span');
        dot.className = 'legend-dot';
        dot.style.background = item.total > 0 ? color : 'transparent';
        const name = document.createElement('span');
        name.className = 'legend-name';
        name.textContent = item.name;
        name.title = item.name;
        const amount = document.createElement('span');
        amount.className = 'legend-amount';
        amount.textContent = formatAmount(item.total);
        const share = document.createElement('span');
        share.className = 'legend-share';
        share.textContent = wedgeTotal && item.total > 0 ? Math.round((item.total / wedgeTotal) * 100) + '%' : '';

        button.append(dot, name, amount, share);
        return button;
    }

    function render() {
        const items = currentItems();
        const colors = palette();
        const total = items.reduce(function (sum, item) { return sum + item.total; }, 0);
        const wedgeTotal = items.reduce(function (sum, item) { return sum + wedgeSize(item); }, 0);

        chart.data.labels = items.map(function (item) { return item.name; });
        chart.data.datasets[0].data = items.map(wedgeSize);
        chart.data.datasets[0].backgroundColor = items.map(function (_, i) { return colors[i % colors.length]; });
        chart.data.datasets[0].borderColor = stashyCssVar('--stashy-surface');
        chart.update();

        centerValue.textContent = stashyNumber(total, 2);
        if (mainCurrency) {
            const currency = document.createElement('span');
            currency.className = 'donut-center-currency';
            currency.textContent = mainCurrency;
            centerValue.append(' ', currency);
        }
        centerLabel.textContent = openGroup ? openGroup.name : 'spent so far';
        subtitle.textContent = openGroup
            ? 'Click a slice to see its transactions'
            : 'Click a category to dig deeper';
        backButton.hidden = openGroup === null;
        legend.replaceChildren.apply(legend, items.map(function (item, i) {
            return legendItem(item, i, colors[i % colors.length], wedgeTotal);
        }));
    }

    backButton.addEventListener('click', function () {
        openGroup = null;
        render();
    });
    document.addEventListener('stashy:themechange', render);
    render();
})();
