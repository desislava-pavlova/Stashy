// The Transactions list loads its rows in two steps: the page draws the first ones at once, and
// this adds the rest from the <template> they wait in, a batch at a time so the page stays
// responsive. Edit mode calls stashyShowAllRows() to get every row before it starts.
(function () {
    var table = document.getElementById('transactions-table');
    var later = table && table.querySelector('template[data-later-rows]');
    if (!later) return;
    var body = later.parentNode;
    var BATCH = 200;

    function addRows(limit) {
        var waiting = later.content;
        for (var added = 0; added < limit && waiting.firstElementChild; added++) {
            body.appendChild(waiting.firstElementChild);
        }
        return Boolean(waiting.firstElementChild);
    }

    function addNextBatch() {
        if (addRows(BATCH)) window.setTimeout(addNextBatch, 0);
    }

    window.stashyShowAllRows = function () { addRows(Infinity); };

    // Back, Forward and Reload return to where you were scrolled to, which needs the whole list
    // there at once.
    var visit = window.performance && window.performance.getEntriesByType('navigation')[0];
    if (visit && visit.type !== 'navigate') {
        window.stashyShowAllRows();
    } else {
        // After the first rows are on screen.
        window.requestAnimationFrame(function () { window.setTimeout(addNextBatch, 0); });
    }
})();
