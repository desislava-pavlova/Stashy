// Number and money formatting shared by every script. base.html loads it on every app page:
// the reconcile checklist formats amounts too, not only the pages with charts.

// The viewer's number style (D10): base.html puts the two marks on <body> and each call reads
// them, so no script keeps a copy that could go stale. The fallback is the server's own default,
// a no-break space, so an amount never wraps in the middle of its digits.
function stashyNumber(value, decimals) {
    const thousands = document.body.dataset.thousandsSeparator || '\u00a0';
    const decimalMark = document.body.dataset.decimalSeparator || '.';
    const formatted = new Intl.NumberFormat('en-US', { minimumFractionDigits: decimals, maximumFractionDigits: decimals })
        .format(value);
    const [whole, fraction] = formatted.split('.');
    const grouped = whole.replace(/,/g, thousands);
    return fraction ? grouped + decimalMark + fraction : grouped;
}

// An amount with its currency, placed the way the server's format_money() places it: "$9.66",
// "-$9.66" and, for a currency that goes after the number, "9.66 €". No symbol, just the number.
function stashyMoney(value, symbol, suffix) {
    const number = stashyNumber(Math.abs(value), 2);
    const sign = value < 0 ? '-' : '';
    if (!symbol) return sign + number;
    return sign + (suffix ? number + ' ' + symbol : symbol + number);
}
