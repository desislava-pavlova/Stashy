// Checks Stashy's own script files in Node, with a tiny fake page (domstub.js): number
// formatting, the data- attribute behaviours of forms.js and stashy.js, the payee suggestions
// (late and failed answers), Edit mode's save messages and the theme script.
//
// Usage (from the project folder):
//   node scripts/dev/js_checks/run.js [js dir] [old js dir]
// The js dir defaults to finance/static/finance/js. The old js dir is optional: two checks
// compare today's scripts with the ones from before they were moved into format.js and
// forms.js (git: the files of the commit before 794d617), and are skipped without it.
// A check that has never failed proves little: mutate.py puts old bugs back one at a time.
const assert = require('assert');
const fs = require('fs');
const path = require('path');
const vm = require('vm');
const { makePage, loadScript, windowFor } = require('./domstub');

const NEW = process.argv[2] || path.resolve(__dirname, '..', '..', '..', 'finance', 'static', 'finance', 'js');
const OLD = process.argv[3];
const SKIP = Symbol('skip');
const NBSP = '\u00a0';
const tests = [];
const test = (name, fn) => tests.push([name, fn]);
const unhandled = [];
process.on('unhandledRejection', (e) => unhandled.push(e));

const localStorage = { getItem: () => null, setItem() {} };

// ---------------------------------------------------------------- format.js
function formatContext(thousands, decimal, dir = NEW, files = ['format.js']) {
    const { document } = makePage();
    if (thousands !== undefined) document.body.setAttribute('data-thousands-separator', thousands);
    if (decimal !== undefined) document.body.setAttribute('data-decimal-separator', decimal);
    let context = { document, window: {} };
    const vmContext = loadScript(path.join(dir, files[0]), context);
    for (const file of files.slice(1)) require('vm').runInContext(fs.readFileSync(path.join(dir, file), 'utf8'), vmContext);
    return vmContext;
}

test('stashyNumber follows the number style on <body>', () => {
    const cases = [
        [NBSP, '.', 1234567.891, 2, `1${NBSP}234${NBSP}567.89`],
        [',', '.', 1234567.891, 2, '1,234,567.89'],
        ['.', ',', 1234567.891, 2, '1.234.567,89'],
        [NBSP, ',', 1234, 0, `1${NBSP}234`],
        [NBSP, '.', 0, 2, '0.00'],
        [NBSP, '.', 999.999, 2, '1' + NBSP + '000.00'],
    ];
    for (const [t, d, value, decimals, expected] of cases) {
        assert.strictEqual(formatContext(t, d).stashyNumber(value, decimals), expected);
    }
});

test('without marks on <body>, stashyNumber falls back to the server default (no-break space, dot)', () => {
    assert.strictEqual(formatContext().stashyNumber(12345.5, 2), `12${NBSP}345.50`);
});

test('stashyMoney places the symbol like format_money()', () => {
    const f = formatContext(NBSP, '.');
    assert.strictEqual(f.stashyMoney(9.66, '$', false), '$9.66');
    assert.strictEqual(f.stashyMoney(-9.66, '$', false), '-$9.66');
    assert.strictEqual(f.stashyMoney(9.66, '€', true), '9.66 €');
    assert.strictEqual(f.stashyMoney(-9.66, '€', true), '-9.66 €');
    assert.strictEqual(f.stashyMoney(-9.66, '', false), '-9.66');
    assert.strictEqual(f.stashyMoney(0, '$', false), '$0.00');
    assert.strictEqual(f.stashyMoney(1234.5, 'лв', true), `1${NBSP}234.50 лв`);
});

// Pull one `    function name(...) {...}` out of an IIFE's source text.
function extract(source, name) {
    const start = source.indexOf(`    function ${name}(`);
    assert.ok(start >= 0, `no function ${name}`);
    const end = source.indexOf('\n    }\n', start);
    return source.slice(start, end + '\n    }\n'.length);
}
// Line endings differ file by file, and extract() looks for \n.
const read = (dir, file) => fs.readFileSync(path.join(dir, file), 'utf8').replace(/\r\n/g, '\n');

function oldAndNewFormatters(thousands, decimal) {
    // old: charts.js's stashyNumber (with its no-break-space swap) + each page's own formatAmount
    const oldNumbers = formatContext(thousands, decimal, OLD, ['charts.js']);
    const newNumbers = formatContext(thousands, decimal, NEW, ['format.js']);
    const run = (source, globals) => {
        const ctx = require('vm').createContext({ Math, ...globals });
        require('vm').runInContext(source + '\nthis.formatAmount = formatAmount;', ctx);
        return ctx.formatAmount;
    };
    return {
        oldDashboard: (symbol, suffix) => run(extract(read(OLD, 'dashboard.js'), 'formatAmount'),
            { stashyNumber: oldNumbers.stashyNumber, mainCurrency: symbol, currencySuffix: suffix }),
        newDashboard: (symbol, suffix) => run(extract(read(NEW, 'dashboard.js'), 'formatAmount'),
            { stashyMoney: newNumbers.stashyMoney, mainCurrency: symbol, currencySuffix: suffix }),
        oldReconcile: (symbol, suffix) => run(extract(read(OLD, 'account_reconcile.js'), 'formatAmount'),
            { stashyNumber: oldNumbers.stashyNumber, symbol, suffix }),
        newReconcile: (symbol, suffix) => run(extract(read(NEW, 'account_reconcile.js'), 'formatAmount'),
            { stashyMoney: newNumbers.stashyMoney, symbol, suffix }),
    };
}

test('the dashboard and the reconcile page format exactly as before (apart from the no-break space)', () => {
    if (!OLD) return SKIP;
    const values = [0, 0.004, -0.004, 1, -1, 9.66, -9.66, 999.995, 1234.5, -1234567.891, 1e7, -0.5];
    let compared = 0;
    for (const [t, d] of [[NBSP, '.'], [',', '.'], ['.', ','], [NBSP, ',']]) {
        const f = oldAndNewFormatters(t, d);
        for (const [symbol, suffix] of [['', false], ['$', false], ['€', true], ['лв', true], ['', true]]) {
            for (const value of values) {
                for (const [oldFn, newFn] of [
                    [f.oldDashboard(symbol, suffix), f.newDashboard(symbol, suffix)],
                    [f.oldReconcile(symbol, suffix), f.newReconcile(symbol, suffix)],
                ]) {
                    // the one intended difference: old code turned the no-break space into a plain one
                    const sameButSpaces = (s) => s.replace(/\u00a0/g, ' ');
                    assert.strictEqual(sameButSpaces(newFn(value)), oldFn(value), `${symbol} ${suffix} ${value} ${t}${d}`);
                    compared++;
                }
            }
        }
    }
    assert.ok(compared > 400, `compared ${compared}`);
});

// ---------------------------------------------------------------- charts.js
test('stashyAlpha turns #rrggbb into rgba and leaves anything else alone', () => {
    const { document } = makePage();
    const c = loadScript(path.join(NEW, 'charts.js'), { document, window: {} });
    assert.strictEqual(c.stashyAlpha('#1f7a4a', 0.13), 'rgba(31, 122, 74, 0.13)');
    assert.strictEqual(c.stashyAlpha('#5CC98A', 0.13), 'rgba(92, 201, 138, 0.13)');
    for (const odd of ['rgb(1, 2, 3)', 'red', '#abc', '#1f7a4a22', '']) assert.strictEqual(c.stashyAlpha(odd, 0.13), odd);
});

test('reports.js no longer builds a colour by appending hex digits', () => {
    assert.ok(!/\+ '22'/.test(read(NEW, 'reports.js')));
    assert.ok(read(NEW, 'reports.js').includes('stashyAlpha(c.income, 0.13)'));
});

test('the average dots are drawn on top of the bars', () => {
    const sandbox = {};
    vm.runInNewContext(extract(read(NEW, 'reports.js'), 'averageMarkers'), sandbox);
    assert.ok(sandbox.averageMarkers([1], { line: '#000', surface: '#fff' }).order < 0);
});

function incomeExpenseChart(incomeExpense) {
    const source = read(NEW, 'reports.js');
    const sandbox = {
        incomeExpense, income: [], spending: [], stackedScales: {}, noLegend: { legend: {} },
        colors: () => ({ net: 'blue' }), stashyNumber: (value, decimals) => value.toFixed(decimals),
        Chart: function (canvas, config) { this.config = config; },
    };
    vm.runInNewContext(extract(source, 'savingsRateLine') + extract(source, 'buildIncomeExpenseChart'), sandbox);
    return sandbox.buildIncomeExpenseChart({}).config;
}

test('the income and expense chart draws the net line and gives each period\'s savings rate', () => {
    const config = incomeExpenseChart({ periods: ['Jan', 'Feb'], net: [60, -10], savings_rate: [60, null] });
    const line = config.data.datasets[0];
    assert.deepStrictEqual([line.type, line.borderColor, line.data.join()], ['line', 'blue', '60,-10']);
    const footer = config.options.plugins.tooltip.callbacks.footer;
    assert.strictEqual(footer([{ dataIndex: 0 }]), 'Savings rate: 60.0%');
    assert.strictEqual(footer([{ dataIndex: 1 }]), 'Savings rate: —');
});

test('the income and expense chart has no net line without two periods', () => {
    const config = incomeExpenseChart({ periods: ['Total'] });
    assert.strictEqual(config.data.datasets.length, 0);
});

function reportChartHeight(categories, indexAxis = 'y') {
    const canvas = {};
    const wrap = { style: {}, querySelector: (s) => (s === 'canvas' ? canvas : { style: {} }) };
    const chart = { canvas, options: { indexAxis }, data: { labels: Array(categories).fill('x') } };
    const sandbox = { charts: [chart] };
    vm.runInNewContext(extract(read(NEW, 'reports.js'), 'resetChartSize'), sandbox);
    sandbox.resetChartSize({ querySelector: () => wrap });
    return wrap.style.height;
}

test('a report chart with many categories is taller, a short one is left alone', () => {
    assert.strictEqual(reportChartHeight(18), '354px');
    assert.strictEqual(reportChartHeight(2), '');
    assert.strictEqual(reportChartHeight(40, 'x'), '');
});

// ---------------------------------------------------------------- stashy.js
function stashyPage() {
    const page = makePage();
    const window = windowFor(page.document);
    const { document } = page;
    loadScript(path.join(NEW, 'stashy.js'), { document, window, localStorage });
    return { ...page, window };
}

test('data-auto-submit sends the form on change, and only for marked controls', () => {
    const { form, add, document } = (() => { const p = stashyPage(); return p; })();
    const f = form();
    let submitted = 0;
    f.submit = () => { submitted++; };
    const marked = f.control('select', { name: 'range', 'data-auto-submit': '' });
    const plain = f.control('select', { name: 'other' });
    plain.dispatch('change');
    assert.strictEqual(submitted, 0);
    marked.dispatch('change');
    assert.strictEqual(submitted, 1);
});

test('data-auto-submit also works for a checkbox, and ignores a control with no form', () => {
    const { form, add, document } = stashyPage();
    const f = form();
    let submitted = 0;
    f.submit = () => { submitted++; };
    f.control('input', { type: 'checkbox', 'data-auto-submit': '' }).dispatch('change');
    assert.strictEqual(submitted, 1);
    const lonely = add(document.body, 'select', { 'data-auto-submit': '' }); // no .form
    assert.doesNotThrow(() => lonely.dispatch('change'));
    assert.strictEqual(submitted, 1);
});

test('data-confirm asks, and a "no" stops the click', () => {
    const { add, document, window } = stashyPage();
    const link = add(document.body, 'a', { href: '/login/', 'data-confirm': 'Sure?' });
    const asked = [];
    window.confirm = (question) => { asked.push(question); return false; };
    assert.strictEqual(link.dispatch('click').defaultPrevented, true);
    window.confirm = (question) => { asked.push(question); return true; };
    assert.strictEqual(link.dispatch('click').defaultPrevented, false);
    assert.deepStrictEqual(asked, ['Sure?', 'Sure?']);
    const other = add(document.body, 'a', { href: '/x/' });
    assert.strictEqual(other.dispatch('click').defaultPrevented, false);
    assert.strictEqual(asked.length, 2);
});

test('data-confirm still works when the click lands on an icon inside the link', () => {
    const { add, document, window } = stashyPage();
    const link = add(document.body, 'a', { 'data-confirm': 'Sure?' });
    const icon = add(link, 'i');
    window.confirm = () => false;
    assert.strictEqual(icon.dispatch('click').defaultPrevented, true);
});

test('data-select-all ticks and clears the boxes of that name in its own form', () => {
    const { form } = stashyPage();
    const f = form();
    const master = f.control('input', { type: 'checkbox', 'data-select-all': 'transaction_id' });
    const boxes = [1, 2, 3].map((n) => f.control('input', { type: 'checkbox', name: 'transaction_id', value: n }));
    const other = f.control('input', { type: 'checkbox', name: 'other' });
    const elsewhere = form();
    const outside = elsewhere.control('input', { type: 'checkbox', name: 'transaction_id' });
    master.checked = true;
    master.dispatch('change');
    assert.deepStrictEqual(boxes.map((b) => b.checked), [true, true, true]);
    assert.strictEqual(other.checked, false);
    assert.strictEqual(outside.checked, false);
    master.checked = false;
    master.dispatch('change');
    assert.deepStrictEqual(boxes.map((b) => b.checked), [false, false, false]);
});

// ---------------------------------------------------------------- forms.js
function formsPage(build) {
    const page = makePage();
    const f = page.form();
    build(f, page);
    const window = windowFor(page.document);
    loadScript(path.join(NEW, 'forms.js'), { document: page.document, window });
    return { ...page, f };
}
function select(f, attrs, options) {
    const el = f.control('select', attrs);
    options.forEach(([value, optionAttrs = {}, selected = false]) => {
        const o = new (require('./domstub').Element)('option', { value, ...optionAttrs });
        o.document = f.document;
        o.selected = selected;
        el.append(o);
    });
    return el;
}

test('forms.js: a select with data-options-follow hides the options of the other type', () => {
    let type, parent;
    formsPage((f) => {
        type = select(f, { name: 'category_type' }, [['expense', {}, true], ['income']]);
        parent = select(f, { name: 'parent', 'data-options-follow': 'category_type' }, [
            ['', {}], ['1', { 'data-category-type': 'expense' }], ['2', { 'data-category-type': 'income' }, true],
        ]);
    });
    const [none, expense, income] = parent.options;
    assert.deepStrictEqual([none.hidden, expense.hidden, income.hidden], [false, false, true]);
    assert.strictEqual(parent.value, '', 'a chosen option that gets hidden is cleared');
    type.value = 'income';
    type.dispatch('change');
    assert.deepStrictEqual([none.hidden, expense.hidden, income.hidden], [false, true, false]);
});

test('forms.js: a ticked data-disables box disables the field it names, now and on change', () => {
    let box, end;
    formsPage((f) => {
        box = f.control('input', { type: 'checkbox', name: 'no_end_date', 'data-disables': 'end_date' });
        box.checked = true;
        end = f.control('input', { name: 'end_date' });
    });
    assert.strictEqual(end.disabled, true);
    box.checked = false;
    box.dispatch('change');
    assert.strictEqual(end.disabled, false);
    box.checked = true;
    box.dispatch('change');
    assert.strictEqual(end.disabled, true);
});

test('forms.js: data-hide-rows hides the named rows only while the select has that value', () => {
    let freq, rows;
    formsPage((f, page) => {
        rows = ['end_date', 'no_end_date', 'end_of_period', 'interval'].map((name) => page.add(f, 'div', { id: `field-${name}` }));
        freq = select(f, { name: 'frequency', 'data-hide-rows': 'end_date no_end_date end_of_period interval nosuch', 'data-hide-rows-when': 'one_time' },
            [['one_time', {}, true], ['monthly']]);
    });
    assert.deepStrictEqual(rows.map((r) => r.hidden), [true, true, true, true]);
    freq.value = 'monthly';
    freq.dispatch('change');
    assert.deepStrictEqual(rows.map((r) => r.hidden), [false, false, false, false]);
    freq.value = 'one_time';
    freq.dispatch('change');
    assert.deepStrictEqual(rows.map((r) => r.hidden), [true, true, true, true]);
});

test('forms.js: the interval shows the unit word of the chosen frequency', () => {
    let freq, interval, f;
    ({ f } = formsPage((form) => {
        freq = select(form, { name: 'frequency' }, [['weekly', {}, true], ['one_time'], ['monthly']]);
        interval = form.control('input', {
            name: 'interval', 'data-unit-follows': 'frequency',
            'data-unit-words': JSON.stringify({ weekly: 'week(s)', monthly: 'month(s)' }),
        });
    }));
    const unit = f.children[f.children.indexOf(interval) + 1];
    assert.ok(unit && unit.className === 'ms-2 text-muted', 'a span follows the interval input');
    assert.strictEqual(unit.textContent, 'week(s)');
    freq.value = 'monthly';
    freq.dispatch('change');
    assert.strictEqual(unit.textContent, 'month(s)');
    freq.value = 'one_time';
    freq.dispatch('change');
    assert.strictEqual(unit.textContent, '');
});

test('forms.js: a data- attribute that names a missing field does nothing and breaks nothing', () => {
    assert.doesNotThrow(() => formsPage((f) => {
        select(f, { name: 'parent', 'data-options-follow': 'no_such_field' }, [['1']]);
        f.control('input', { type: 'checkbox', 'data-disables': 'nope' });
        f.control('input', { name: 'interval', 'data-unit-follows': 'nope', 'data-unit-words': '{}' });
    }));
});

test('forms.js: one select can hide rows and also be followed by the interval', () => {
    let freq, rows, interval, f;
    ({ f } = formsPage((form, page) => {
        rows = ['end_date', 'interval'].map((name) => page.add(form, 'div', { id: `field-${name}` }));
        freq = select(form, { name: 'frequency', 'data-hide-rows': 'end_date interval', 'data-hide-rows-when': 'one_time' },
            [['monthly', {}, true], ['one_time']]);
        interval = form.control('input', { name: 'interval', 'data-unit-follows': 'frequency', 'data-unit-words': '{"monthly":"month(s)"}' });
    }));
    freq.value = 'one_time';
    freq.dispatch('change');
    assert.deepStrictEqual(rows.map((r) => r.hidden), [true, true]);
    assert.strictEqual(f.children[f.children.indexOf(interval) + 1].textContent, '');
});

// ----------------------------------------------------------- payee-autofill.js
function payeePage() {
    const page = makePage();
    const f = page.form();
    const field = page.add(f, 'div', {
        class: 'payee-field', 'data-payee-autofill': '',
        'data-autofill-url': '/api/payee-autofill/', 'data-payee-list-url': '/api/payees/',
    });
    const payee = page.add(field, 'input', { name: 'payee_name' });
    payee.form = f;
    const names = page.add(field, 'div', { 'data-payee-names': '', hidden: '' });
    const combos = page.add(field, 'div', { 'data-payee-combos': '', hidden: '' });
    const category = select(f, { name: 'category' }, [['', {}, true], ['5'], ['6']]);
    const memo = f.control('input', { name: 'memo' });
    const amount = f.control('input', { name: 'amount' });

    const calls = [];
    const fetch = (url) => new Promise((resolve, reject) => calls.push({ url, resolve, reject }));
    let timers = [];
    const setTimeoutStub = (fn) => { timers.push(fn); return timers.length; };
    const clearTimeoutStub = (id) => { timers[id - 1] = null; };
    const runTimers = () => { const due = timers.filter(Boolean); timers = []; due.forEach((fn) => fn()); };
    // stashy.js first, as base.html does: it has the stashyGetJson() payee-autofill.js calls.
    const context = loadScript(path.join(NEW, 'stashy.js'), {
        document: page.document, window: windowFor(page.document), localStorage, fetch,
        setTimeout: setTimeoutStub, clearTimeout: clearTimeoutStub,
    });
    require('vm').runInContext(fs.readFileSync(path.join(NEW, 'payee-autofill.js'), 'utf8'), context);
    const json = (data) => ({ ok: true, status: 200, json: () => Promise.resolve(data) });
    const flush = () => new Promise((resolve) => setImmediate(resolve));
    const type = (text) => { payee.value = text; payee.dispatch('input'); };
    return { payee, names, combos, category, memo, amount, calls, runTimers, json, flush, type };
}

test('payee-autofill starts itself from the data- attributes and loads the payee list', async () => {
    const p = payeePage();
    assert.deepStrictEqual(p.calls.map((c) => c.url), ['/api/payees/']);
    p.calls[0].resolve(p.json({ payees: ['Lidl', 'Aldi'] }));
    await p.flush();
    p.type('li');
    assert.strictEqual(p.names.children.length, 1);
    assert.strictEqual(p.names.children[0].textContent, 'Lidl');
    assert.strictEqual(p.names.hidden, false);
});

test('payee-autofill fills category, memo and amount from a single remembered combo', async () => {
    const p = payeePage();
    p.calls[0].resolve(p.json({ payees: [] }));
    p.type('Lidl');
    p.runTimers();
    assert.strictEqual(p.calls[1].url, '/api/payee-autofill/?name=Lidl');
    p.calls[1].resolve(p.json({ combos: [{ category_id: 5, memo: 'weekly shop', amount: '-20.00' }] }));
    await p.flush();
    assert.deepStrictEqual([p.category.value, p.memo.value, p.amount.value], ['5', 'weekly shop', '-20.00']);
});

test('payee-autofill offers several combos as buttons', async () => {
    const p = payeePage();
    p.calls[0].resolve(p.json({ payees: [] }));
    p.type('Lidl');
    p.runTimers();
    p.calls[1].resolve(p.json({ combos: [{ category_id: 5, category_name: 'Food' }, { category_id: 6, memo: 'x' }] }));
    await p.flush();
    assert.strictEqual(p.combos.children.length, 2);
    assert.strictEqual(p.combos.hidden, false);
    assert.strictEqual(p.category.value, '', 'nothing is filled until one is picked');
});

test('payee-autofill ignores an answer that arrives after the name changed', async () => {
    const p = payeePage();
    p.calls[0].resolve(p.json({ payees: [] }));
    p.type('Lidl');
    p.runTimers();            // lookup for "Lidl" is now in flight
    p.type('Lidl Express');   // the person keeps typing
    p.calls[1].resolve(p.json({ combos: [{ category_id: 5, memo: 'old payee memo', amount: '-1.00' }] }));
    await p.flush();
    assert.deepStrictEqual([p.category.value, p.memo.value, p.amount.value], ['', '', '']);
});

test('payee-autofill: when two lookups overlap, only the newest answer counts, whatever the order', async () => {
    const p = payeePage();
    p.calls[0].resolve(p.json({ payees: [] }));
    p.type('Lidl');
    p.runTimers();            // lookup 1 in flight
    p.type('Aldi');
    p.runTimers();            // lookup 2 in flight
    p.calls[2].resolve(p.json({ combos: [{ category_id: 6, memo: 'aldi memo' }] }));  // newest first
    await p.flush();
    p.calls[1].resolve(p.json({ combos: [{ category_id: 5, memo: 'lidl memo' }] }));  // older, late
    await p.flush();
    assert.deepStrictEqual([p.category.value, p.memo.value], ['6', 'aldi memo']);
});

test('payee-autofill copes with an error page, a non-JSON reply and a failed request', async () => {
    const p = payeePage();
    p.calls[0].resolve({ ok: false, status: 500, json: () => { throw new SyntaxError('not json'); } });
    p.type('Lidl');
    p.runTimers();
    p.calls[1].resolve({ ok: true, status: 200, json: () => Promise.reject(new SyntaxError('not json')) });
    await p.flush();
    p.type('Lidl 2');
    p.runTimers();
    p.calls[2].reject(new TypeError('Failed to fetch'));
    await p.flush();
    p.type('Lidl 3');
    p.runTimers();
    p.calls[3].resolve({ ok: false, status: 403, json: () => Promise.resolve({ combos: [{ category_id: 5 }] }) });
    await p.flush();
    assert.deepStrictEqual([p.category.value, p.memo.value, p.amount.value], ['', '', '']);
    assert.strictEqual(p.combos.hidden, true);
});

// ------------------------------------------------- transaction-quick-edit.js
function quickEditFunctions() {
    const source = read(NEW, 'transaction-quick-edit.js');
    const code = ['saveFailureMessage', 'showSaveResult', 'saveRow'].map((n) => extract(source, n)).join('\n');
    const log = { cleared: 0, applied: null, flashed: 0, errors: null };
    const context = require('vm').createContext({
        URLSearchParams, Promise, fetch: null,
        csrfInput: { value: 'token' }, quickEditUrlBase: '/transactions/0/quick-edit/',
        clearRowErrors: () => { log.cleared++; },
        applyRow: (row, data) => { log.applied = data; },
        flashSaved: () => { log.flashed++; },
        showRowErrors: (row, errors) => { log.errors = errors; },
    });
    require('vm').runInContext(code + '\nthis.saveRow = saveRow;', context);
    const newRow = () => ({ dataset: { pk: '7' }, title: '', querySelector: () => null, querySelectorAll: () => [] });
    return { context, log, newRow };
}
const reply = (status, body, extra = {}) => ({
    status, ok: status < 400, redirected: false, ...extra,
    json: () => (body === undefined ? Promise.reject(new SyntaxError('Unexpected token <')) : Promise.resolve(body)),
});

test('Edit mode: a save that works applies the row and flashes it', async () => {
    const { context, log, newRow } = quickEditFunctions();
    const row = newRow();
    context.fetch = (url, options) => { context.seen = { url, options }; return Promise.resolve(reply(200, { ok: true, row: { date: 'x' } })); };
    await context.saveRow(row);
    assert.strictEqual(context.seen.url, '/transactions/7/quick-edit/');
    assert.deepStrictEqual(log.applied, { date: 'x' });
    assert.strictEqual(log.flashed, 1);
    assert.strictEqual(row.title, '');
});

test('Edit mode: the form refusing a value shows its errors, not a connection message', async () => {
    const { context, log, newRow } = quickEditFunctions();
    const row = newRow();
    context.fetch = () => Promise.resolve(reply(400, { ok: false, errors: { amount: ['Required'] } }));
    await context.saveRow(row);
    assert.deepStrictEqual(log.errors, { amount: ['Required'] });
    assert.strictEqual(row.title, '');
});

test('Edit mode: a page instead of JSON says what happened, and never blames the connection', async () => {
    const cases = [
        [reply(403, undefined), /out of date, or you were signed out/],
        [reply(200, undefined, { redirected: true }), /out of date, or you were signed out/],
        [reply(500, undefined), /ran into a problem/],
        [reply(502, undefined), /ran into a problem/],
        [reply(404, undefined), /server answered 404/],
    ];
    for (const [response, pattern] of cases) {
        const { context, log, newRow } = quickEditFunctions();
        const row = newRow();
        context.fetch = () => Promise.resolve(response);
        await context.saveRow(row);
        assert.match(row.title, pattern);
        assert.doesNotMatch(row.title, /connection/);
        assert.strictEqual(log.cleared, 1, 'last time\'s red marks are cleared first');
        assert.strictEqual(log.applied, null);
    }
});

test('Edit mode: only a request that never got a reply says "check your connection"', async () => {
    const { context, log, newRow } = quickEditFunctions();
    const row = newRow();
    context.fetch = () => Promise.reject(new TypeError('Failed to fetch'));
    await context.saveRow(row);
    assert.strictEqual(row.title, 'Could not save - check your connection.');
    assert.strictEqual(log.cleared, 0);
});

test('Edit mode: a script error while showing a good reply is not reported as a bad connection', async () => {
    const { context, newRow } = quickEditFunctions();
    const row = newRow();
    context.applyRow = () => { throw new Error('boom'); };
    context.fetch = () => Promise.resolve(reply(200, { ok: true, row: {} }));
    await assert.rejects(() => context.saveRow(row), /boom/);
    assert.doesNotMatch(row.title, /connection/);
});

test('Edit mode: the payee list is asked for again after a failed load', async () => {
    const source = read(NEW, 'transaction-quick-edit.js');
    const added = [];
    const answers = [null, { payees: ['Lidl'] }];
    let requests = 0;
    const context = require('vm').createContext({
        Promise,
        window: { stashyGetJson: () => { requests++; return Promise.resolve(answers.shift()); } },
        table: { dataset: { payeeListUrl: '/api/payees/' } },
        payeeNamesList: { appendChild: (option) => added.push(option.value) },
        document: { createElement: () => ({}) },
    });
    require('vm').runInContext('var payeeNamesLoaded = false;\n' + extract(source, 'loadPayeeNames'), context);
    const load = async () => {
        context.loadPayeeNames();
        await new Promise((resolve) => setImmediate(resolve));
    };
    await load();
    await load();
    await load();   // loaded now, so no third request
    assert.strictEqual(requests, 2);
    assert.deepStrictEqual(added, ['Lidl']);
});

// ------------------------------------------------------ transaction-rows.js
function rowsPage(count, visit) {
    const shown = [];
    const waiting = Array.from({ length: count }, (_, i) => i + 1);
    const content = { get firstElementChild() { return waiting.length ? waiting[0] : null; } };
    const body = { appendChild: (row) => { shown.push(row); waiting.shift(); } };
    const later = { content, parentNode: body };
    const timers = [];
    const window = {
        setTimeout: (fn) => timers.push(fn),
        requestAnimationFrame: (fn) => timers.push(fn),
        performance: { getEntriesByType: () => [{ type: visit }] },
    };
    loadScript(path.join(NEW, 'transaction-rows.js'), {
        window, Boolean, document: { getElementById: () => ({ querySelector: () => later }) },
    });
    return { window, shown, timers };
}

test('transaction rows: the rest arrive in batches, after the first paint', () => {
    const { shown, timers } = rowsPage(450, 'navigate');
    assert.strictEqual(shown.length, 0);
    const counts = [];
    while (timers.length) {
        timers.shift()();
        counts.push(shown.length);
    }
    assert.deepStrictEqual(counts, [0, 200, 400, 450]);
});

test('transaction rows: Edit mode can ask for every row at once', () => {
    const { window, shown } = rowsPage(450, 'navigate');
    window.stashyShowAllRows();
    assert.strictEqual(shown.length, 450);
});

test('transaction rows: Back and Reload get the whole list at once', () => {
    for (const visit of ['back_forward', 'reload']) {
        assert.strictEqual(rowsPage(450, visit).shown.length, 450);
    }
});

// -------------------------------------------------------------- row-mark.js
function markPage({ names = ['a', 'b', 'c'], saved = null, waiting = [] } = {}) {
    const handlers = {};
    const store = saved ? { 'stashyRow:/payees/': saved } : {};
    const table = { classList: { contains: () => table.editing }, editing: false };
    const makeRow = (name) => {
        const classes = new Set();
        const row = {
            dataset: { pk: name }, hidden: false, classes, scrolled: false,
            classList: { add: (c) => classes.add(c), remove: (c) => classes.delete(c) },
            querySelector: () => null,
            getClientRects: () => (row.hidden ? [] : [1]),
            scrollIntoView: () => { row.scrolled = true; },
            closest: (selector) => (selector === 'tr' ? row : table),
        };
        return row;
    };
    const rows = names.map(makeRow);
    table.querySelectorAll = () => rows;
    const window = {
        location: { pathname: '/payees/' },
        sessionStorage: { getItem: (k) => store[k] || null, setItem: (k, v) => { store[k] = v; } },
        addEventListener: (type, fn) => { handlers[type] = fn; },
        stashyShowAllRows: () => rows.push(...waiting.map(makeRow)),
    };
    loadScript(path.join(NEW, 'row-mark.js'), {
        window,
        document: { querySelectorAll: () => [table], addEventListener: (t, fn) => { handlers[t] = fn; } },
    });
    const press = (key, target = { tagName: 'BODY' }) => {
        const event = { key, target, prevented: false, preventDefault() { this.prevented = true; } };
        handlers.keydown(event);
        return event;
    };
    return {
        rows, table, store, press,
        click: (row) => handlers.click({ target: row }),
        load: () => handlers.load(),
        marked: () => rows.filter((r) => r.classes.has('row-marked')).map((r) => r.dataset.pk),
    };
}

test('row mark: a click marks one row, and the arrows move it past hidden rows', () => {
    const page = markPage();
    page.click(page.rows[0]);
    page.rows[1].hidden = true;
    assert.strictEqual(page.press('ArrowDown').prevented, true);
    assert.deepStrictEqual(page.marked(), ['c']);
    page.press('ArrowDown');
    assert.deepStrictEqual(page.marked(), ['c']);
    assert.strictEqual(page.store['stashyRow:/payees/'], '0:c');
});

test('row mark: the arrows are left alone in a box, in Edit mode and with no mark', () => {
    const page = markPage();
    assert.strictEqual(page.press('ArrowDown').prevented, false);
    page.click(page.rows[0]);
    assert.strictEqual(page.press('ArrowDown', { tagName: 'INPUT' }).prevented, false);
    page.table.editing = true;
    assert.strictEqual(page.press('ArrowDown').prevented, false);
    assert.deepStrictEqual(page.marked(), ['a']);
});

test('row mark: coming back marks the remembered row, adding the waiting rows if needed', () => {
    const near = markPage({ saved: '0:b' });
    near.load();
    assert.deepStrictEqual(near.marked(), ['b']);
    assert.strictEqual(near.rows.length, 3);
    const far = markPage({ saved: '0:z', waiting: ['z'] });
    far.load();
    assert.deepStrictEqual(far.marked(), ['z']);
    assert.strictEqual(far.rows[3].scrolled, true);
});

test('row mark: two report subcategories with one name are told apart', () => {
    const page = markPage({ names: ['x', 'y'] });
    page.rows.forEach((row, i) => {
        row.dataset = { catParent: `spend-${i}` };
        row.querySelector = (s) => (s === 'td' ? { textContent: ' Other ' } : null);
    });
    page.click(page.rows[1]);
    assert.strictEqual(page.store['stashyRow:/payees/'], '0:spend-1:Other');
});

// ------------------------------------------------------------- dashboard.js
test('the dashboard link is built exactly as before for every real category', () => {
    if (!OLD) return SKIP;
    const run = (dir, openGroup, item) => {
        const ctx = require('vm').createContext({
            URLSearchParams, period: { start: '2026-09-01', end: '2026-09-30' },
            transactionsUrl: '/transactions/', openGroup,
        });
        require('vm').runInContext(extract(read(dir, 'dashboard.js'), 'transactionsLink') + '\nthis.f = transactionsLink;', ctx);
        return ctx.f(item);
    };
    const group = { id: 1, children: [] };
    for (const [openGroup, item] of [
        [null, { id: 7, with_subcategories: false }],
        [null, { id: 7 }],
        [group, { id: 9, with_subcategories: false }],
        [group, { id: 9, with_subcategories: true }],
    ]) {
        assert.strictEqual(run(NEW, openGroup, item), run(OLD, openGroup, item));
    }
    assert.strictEqual(run(NEW, null, { id: 7 }),
        '/transactions/?start=2026-09-01&end=2026-09-30&category=7&with_subcategories=1');
});

// ------------------------------------------------------------------- theme-init
test('theme-init.js sets the saved or the system theme on <html>', () => {
    const run = (saved, dark) => {
        const { document } = makePage();
        loadScript(path.join(NEW, 'theme-init.js'), {
            document, localStorage: { getItem: () => saved },
            window: { matchMedia: () => ({ matches: dark }) },
        });
        return document.documentElement.getAttribute('data-bs-theme');
    };
    assert.strictEqual(run('dark', false), 'dark');
    assert.strictEqual(run('light', true), 'light');
    assert.strictEqual(run(null, true), 'dark');
    assert.strictEqual(run('nonsense', false), 'light');
    const { document } = makePage();
    loadScript(path.join(NEW, 'theme-init.js'), {   // storage blocked (a private window)
        document, localStorage: { getItem: () => { throw new Error('blocked'); } },
        window: { matchMedia: () => ({ matches: true }) },
    });
    assert.strictEqual(document.documentElement.getAttribute('data-bs-theme'), 'dark');
});

test('the theme-color <meta> follows the theme, at load and on the switch', () => {
    const page = makePage();
    const { document } = page;
    const meta = page.add(document.body, 'meta', { name: 'theme-color', 'data-light': '#aaa', 'data-dark': '#bbb' });
    const toggle = page.add(document.body, 'button', { 'data-theme-toggle': '' });
    document.dispatchEvent = () => {};
    const window = windowFor(document);
    const context = loadScript(path.join(NEW, 'theme-init.js'), {
        document, window, CustomEvent: class {}, localStorage: { getItem: () => 'dark', setItem() {} },
    });
    assert.strictEqual(meta.getAttribute('content'), '#bbb');
    require('vm').runInContext(fs.readFileSync(path.join(NEW, 'stashy.js'), 'utf8'), context);
    toggle.dispatch('click');
    assert.strictEqual(meta.getAttribute('content'), '#aaa');
});

// ------------------------------------------------------------------------ run
(async () => {
    let failed = 0;
    let skipped = 0;
    for (const [name, fn] of tests) {
        try {
            const result = await fn();
            if (result === SKIP) skipped++;
            console.log(result === SKIP ? 'skip ' : 'ok   ', name);
        } catch (e) { failed++; console.log('FAIL ', name, '\n     ', e.message.split('\n').slice(0, 6).join('\n      ')); }
    }
    if (unhandled.length) { failed++; console.log('FAIL  unhandled rejections:', unhandled.map(String)); }
    const note = skipped ? ` (${skipped} skipped: no old js dir given)` : '';
    console.log(`\n${tests.length - failed - skipped} of ${tests.length} passed${note}`);
    process.exit(failed ? 1 : 0);
})();
