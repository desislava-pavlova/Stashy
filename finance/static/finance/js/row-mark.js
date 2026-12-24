// Marks where you are in a list: a clicked row is highlighted, the up and down arrows move the
// mark, and the page remembers it for when you come back. A table asks for it with
// data-row-mark. Only the browser keeps the row (sessionStorage, for this tab).
(function () {
    var TYPING = ['INPUT', 'SELECT', 'TEXTAREA'];
    var storageKey = 'stashyRow:' + window.location.pathname;
    var marked = null;

    function tables() {
        return Array.prototype.slice.call(document.querySelectorAll('table[data-row-mark]'));
    }

    // The rows that hold an item: not the group headings or the "nothing here" row.
    function itemRows(table) {
        return Array.prototype.slice.call(table.querySelectorAll('tbody tr')).filter(function (row) {
            return !row.querySelector('td[colspan]');
        });
    }

    // What tells this row from the others after a reload, whatever the sort order.
    function nameOf(row) {
        var link = row.querySelector('a[href]');
        var cell = row.querySelector('td');
        // A report's subcategory has no id of its own, and two categories may each have an
        // "Other", so its parent is part of the name.
        return row.dataset.pk || row.dataset.catId
            || (link && link.getAttribute('href').split('?')[0])
            || (row.dataset.catParent || '') + ':' + (cell ? cell.textContent.trim() : '');
    }

    function remember(row) {
        var table = row.closest('table[data-row-mark]');
        try {
            window.sessionStorage.setItem(storageKey, tables().indexOf(table) + ':' + nameOf(row));
        } catch (error) { /* a private window may refuse storage */ }
    }

    function mark(row) {
        if (marked) marked.classList.remove('row-marked');
        marked = row;
        row.classList.add('row-marked');
        remember(row);
    }

    function move(step) {
        // A collapsed subcategory has no box on screen, so the arrows pass it by.
        var rows = [].concat.apply([], tables().map(itemRows)).filter(function (row) {
            return row === marked || row.getClientRects().length > 0;
        });
        var next = rows[rows.indexOf(marked) + step];
        if (!next) return;
        mark(next);
        next.scrollIntoView({ block: 'nearest' });
    }

    document.addEventListener('click', function (event) {
        var row = event.target.closest('tr');
        var table = row && row.closest('table[data-row-mark]');
        if (table && itemRows(table).indexOf(row) !== -1) mark(row);
    });

    document.addEventListener('keydown', function (event) {
        var step = { ArrowUp: -1, ArrowDown: 1 }[event.key];
        if (!step || !marked || event.ctrlKey || event.altKey || event.metaKey || event.shiftKey) return;
        // In a box, and in Transactions' Edit mode, the arrows belong to the boxes.
        if (TYPING.indexOf(event.target.tagName) !== -1) return;
        if (marked.closest('table').classList.contains('editing')) return;
        event.preventDefault();
        move(step);
    });

    function rememberedRow() {
        var saved;
        try {
            saved = window.sessionStorage.getItem(storageKey);
        } catch (error) { return null; }
        if (!saved) return null;
        var split = saved.indexOf(':');
        var table = tables()[Number(saved.slice(0, split))];
        var name = saved.slice(split + 1);
        var find = function () {
            return itemRows(table).filter(function (row) { return nameOf(row) === name; })[0];
        };
        if (!table) return null;
        // The row may still be waiting to be added (transaction-rows.js).
        if (!find() && window.stashyShowAllRows) window.stashyShowAllRows();
        return find() || null;
    }

    // After the page's own scripts, which add rows and fold subcategories away.
    window.addEventListener('load', function () {
        var row = rememberedRow();
        if (!row || row.getClientRects().length === 0) return;
        mark(row);
        row.scrollIntoView({ block: 'nearest' });
    });
})();
