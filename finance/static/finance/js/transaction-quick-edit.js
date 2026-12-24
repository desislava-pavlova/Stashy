// Transactions list "Edit mode": every row's cells double as editable fields, and each field
// autosaves itself on change via the transaction_quick_edit endpoint, which reuses
// TransactionForm server-side.
//
// The page arrives with view cells only. Each row carries its raw values as data- attributes.
// While Edit mode is on, a row gets its controls (copied from the one shared
// #quick-edit-controls template) as it comes near the screen, so the first click doesn't have
// to build a thousand rows at once. A date box gets its calendar the first time it's focused.
// Which of a row's two faces shows is decided by one class on the table (stashy.css).
(function () {
    var table = document.getElementById('transactions-table');
    if (!table) return;
    var toggleBtn = document.getElementById('edit-mode-toggle');
    var csrfInput = document.querySelector('#transactions-csrf input[name=csrfmiddlewaretoken]');
    var quickEditUrlBase = table.dataset.quickEditUrlBase;
    var controlsTemplate = document.getElementById('quick-edit-controls');
    var payeeNamesList = document.getElementById('quick-edit-payee-names');
    var payeeNamesLoaded = false;
    var filterFields = document.getElementById('transaction-filter-fields');
    var filterHint = document.getElementById('edit-mode-filter-hint');
    // Everything that would leave the page: the sort headers, the page links and "Clear all filters".
    var LOCKED_LINKS = '#transaction-filters a, #transactions-table thead a, .pagination a';
    var rowWatcher = null;

    function isEditing() {
        return table.classList.contains('editing');
    }

    function fillControl(control, values) {
        var amount = parseFloat(values.amount);
        switch (control.dataset.cell) {
            case 'date': control.value = values.date; break;
            case 'transaction_number': control.value = values.number; break;
            case 'account_name': control.value = values.account; break;
            case 'payee': control.value = values.payee; break;
            case 'category_name':
                // Transfer categories aren't in the shared list (they aren't picked by hand),
                // but a transaction already filed under one still shows it, selected.
                if (values.categoryLabel) control.add(new Option(values.categoryLabel, values.category));
                control.value = values.category;
                break;
            case 'memo': control.value = values.memo; break;
            case 'payment': control.value = amount < 0 ? values.amount.replace('-', '') : ''; break;
            case 'deposit': control.value = amount > 0 ? values.amount : ''; break;
            case 'reconciled': control.checked = values.reconciled === '1'; break;
        }
    }

    function buildRow(row) {
        if (row.classList.contains('quick-edit-ready')) return;
        var controls = controlsTemplate.content.cloneNode(true);
        controls.querySelectorAll('[data-cell]').forEach(function (control) {
            fillControl(control, row.dataset);
            row.querySelector('[data-view="' + control.dataset.cell + '"]').after(control);
        });
        row.classList.add('quick-edit-ready');
    }

    function unbuiltRows() {
        return table.querySelectorAll('tbody tr[data-pk]:not(.quick-edit-ready)');
    }

    // Rows within a screen or so of the visible part are built; the rest wait until you scroll
    // towards them. Until a row is built it keeps showing its text, never an empty row.
    function watchRows() {
        if (!('IntersectionObserver' in window)) {
            unbuiltRows().forEach(buildRow);
            return;
        }
        rowWatcher = new IntersectionObserver(function (entries) {
            entries.forEach(function (entry) {
                if (!entry.isIntersecting) return;
                buildRow(entry.target);
                rowWatcher.unobserve(entry.target);
            });
        }, { rootMargin: '800px 0px' });
        unbuiltRows().forEach(function (row) { rowWatcher.observe(row); });
    }

    function stopWatchingRows() {
        if (rowWatcher) rowWatcher.disconnect();
        rowWatcher = null;
    }

    function loadPayeeNames() {
        if (payeeNamesLoaded || !payeeNamesList || !table.dataset.payeeListUrl) return;
        payeeNamesLoaded = true;
        window.stashyGetJson(table.dataset.payeeListUrl).then(function (data) {
            if (!data) {
                payeeNamesLoaded = false;   // ask again the next time Edit mode is switched on
                return;
            }
            (data.payees || []).forEach(function (name) {
                var option = document.createElement('option');
                option.value = name;
                payeeNamesList.appendChild(option);
            });
        });
    }

    // While editing, the filters and every link that reloads the page are locked: a reload
    // would leave Edit mode and lose a field still being typed in.
    function lockFilters(on) {
        if (filterFields) filterFields.disabled = on;
        if (filterHint) filterHint.hidden = !on;
        document.querySelectorAll(LOCKED_LINKS).forEach(function (link) {
            link.classList.toggle('edit-locked', on);
            if (on) {
                link.setAttribute('aria-disabled', 'true');
                link.setAttribute('tabindex', '-1');
            } else {
                link.removeAttribute('aria-disabled');
                link.removeAttribute('tabindex');
            }
        });
    }

    function setEditing(on) {
        table.classList.toggle('editing', on);
        lockFilters(on);
        toggleBtn.innerHTML = on
            ? '<i class="bi bi-check-lg me-1"></i>Done editing'
            : '<i class="bi bi-pencil-square me-1"></i>Edit mode';
        toggleBtn.classList.toggle('btn-primary', on);
        toggleBtn.classList.toggle('btn-outline-secondary', !on);
    }

    toggleBtn.addEventListener('click', function () {
        var on = !isEditing();
        if (on) {
            loadPayeeNames();
            if (window.stashyShowAllRows) window.stashyShowAllRows();
            watchRows();
        } else {
            stopWatchingRows();
        }
        setEditing(on);
    });

    // A locked link can still be reached by keyboard shortcuts or an old focus; ignore it.
    document.addEventListener('click', function (event) {
        if (isEditing() && event.target.closest(LOCKED_LINKS)) event.preventDefault();
    }, true);

    table.addEventListener('focusin', function (event) {
        var input = event.target;
        if (input.dataset.cell !== 'date' || input._flatpickr) return;
        window.stashyDatepicker(input).open();
    });

    function clearRowErrors(row) {
        row.querySelectorAll('.is-invalid').forEach(function (el) {
            el.classList.remove('is-invalid');
            el.removeAttribute('aria-invalid');
            el.removeAttribute('title');
        });
        row.removeAttribute('title');
    }

    // The amount has no box of its own: it is the Payment and Deposit pair.
    function inputsFor(row, field) {
        if (field === 'amount') return row.querySelectorAll('.quick-edit-payment, .quick-edit-deposit');
        return row.querySelectorAll('[data-field="' + field + '"]');
    }

    function showRowErrors(row, errors) {
        Object.keys(errors).forEach(function (field) {
            var message = errors[field].join(' ');
            var inputs = inputsFor(row, field);
            if (inputs.length) {
                inputs.forEach(function (input) {
                    input.classList.add('is-invalid');
                    input.setAttribute('aria-invalid', 'true');
                    input.title = message;
                });
            } else {
                row.title = message;
            }
        });
    }

    function flashSaved(row) {
        row.classList.add('quick-edit-saved');
        window.setTimeout(function () { row.classList.remove('quick-edit-saved'); }, 600);
    }

    function applyRow(row, data) {
        row.querySelector('[data-view="date"]').textContent = data.date;
        row.querySelector('[data-view="transaction_number"]').textContent = data.transaction_number;
        // These four can be cut off with "…", so their hover text changes with them.
        ['account_name', 'payee', 'category_name', 'memo'].forEach(function (view) {
            var cell = row.querySelector('[data-view="' + view + '"]');
            cell.textContent = data[view];
            cell.title = data[view];
        });
        row.querySelector('[data-view="payment"]').textContent = data.payment;
        row.querySelector('[data-view="deposit"]').textContent = data.deposit;
        row.querySelector('[data-view="reconciled"]').innerHTML = data.reconciled
            ? '<i class="bi bi-check-lg" aria-hidden="true"></i><span class="visually-hidden">Reconciled</span>'
            : '—';
        row.classList.toggle('row-reconciled', data.reconciled);
    }

    function saveRow(row) {
        var pk = row.dataset.pk;
        var payment = row.querySelector('.quick-edit-payment');
        var deposit = row.querySelector('.quick-edit-deposit');
        // Both boxes empty is sent as empty, so the form answers "This field is required" and the
        // row isn't quietly saved as 0.00.
        var amount = '';
        if (payment && payment.value) amount = '-' + payment.value;
        else if (deposit && deposit.value) amount = deposit.value;

        var body = new URLSearchParams();
        body.set('csrfmiddlewaretoken', csrfInput.value);
        body.set('amount', amount);
        row.querySelectorAll('[data-field]').forEach(function (field) {
            var name = field.dataset.field;
            if (field.type === 'checkbox') {
                if (field.checked) body.set(name, 'on');
            } else {
                body.set(name, field.value);
            }
        });

        // The second function answers only a request that never got a reply, so a script error
        // while showing a reply is never reported as a bad connection.
        return fetch(quickEditUrlBase.replace('/0/', '/' + pk + '/'), {
            method: 'POST', body: body, headers: { 'X-Requested-With': 'XMLHttpRequest' },
        }).then(
            function (response) {
                return response.json().then(
                    function (data) { showSaveResult(row, response, data); },
                    function () { showSaveResult(row, response, null); }
                );
            },
            function () { row.title = 'Could not save - check your connection.'; }
        );
    }

    function showSaveResult(row, response, data) {
        // Whatever the answer, last time's red marks go: only this save's problem stays.
        clearRowErrors(row);
        if (!data) {
            row.title = saveFailureMessage(response);
        } else if (data.ok) {
            applyRow(row, data.row);
            flashSaved(row);
        } else {
            showRowErrors(row, data.errors || {});
        }
    }

    // Why a save got no JSON back. Only Stashy's own answers are JSON: a refused request (403),
    // a server error and a redirect to the login page all come back as a web page.
    function saveFailureMessage(response) {
        if (response.redirected || response.status === 403) {
            return 'Could not save - the page is out of date, or you were signed out. Reload it and try again.';
        }
        if (response.status >= 500) return 'Could not save - Stashy ran into a problem. Try again in a moment.';
        return 'Could not save (the server answered ' + response.status + ').';
    }

    // One save at a time per row. The server answers on several threads, so two quick changes
    // sent one after the other could finish in the opposite order, and the older would then
    // overwrite the newer. A change made while a save is running only marks the row; when that
    // save ends, the row is saved once more with whatever its boxes hold by then.
    var saving = new WeakSet();
    var changedWhileSaving = new WeakSet();

    function queueSave(row) {
        if (saving.has(row)) {
            changedWhileSaving.add(row);
            return;
        }
        saving.add(row);
        // Built this way so that even a save that throws before it starts frees the row.
        new Promise(function (resolve) { resolve(saveRow(row)); }).finally(function () {
            saving.delete(row);
            if (changedWhileSaving.delete(row)) queueSave(row);
        });
    }

    // Typing in Payment clears Deposit and vice versa - only one side of a transfer at a time.
    table.addEventListener('input', function (event) {
        var target = event.target;
        var row = target.closest('tr');
        if (!row) return;
        if (target.classList.contains('quick-edit-payment') && target.value) {
            var deposit = row.querySelector('.quick-edit-deposit');
            if (deposit) deposit.value = '';
        } else if (target.classList.contains('quick-edit-deposit') && target.value) {
            var payment = row.querySelector('.quick-edit-payment');
            if (payment) payment.value = '';
        }
    });

    // Every control in a row has the class quick-edit-cell. Keying on it, not on data-field, is what
    // lets a change to only the Payment or Deposit box save: those two have no data-field of their
    // own (saveRow() works the amount out from the pair).
    table.addEventListener('change', function (event) {
        var control = event.target.closest('.quick-edit-cell');
        if (!control) return;
        var row = control.closest('tr');
        if (row) queueSave(row);
    });
})();
