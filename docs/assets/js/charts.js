// Shared Chart.js setup: colors that follow the light/dark theme, and Stashy's number style on
// the axes and tooltips (stashyNumber, from format.js). Only the pages with charts load this
// file, after Chart.js itself.

function stashyCssVar(name) {
    return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
}

// A "#rrggbb" color at the given opacity, as "rgba(r, g, b, opacity)". Anything else (a named
// color, "rgb(...)") comes back unchanged: the fill is then fully opaque, never broken.
function stashyAlpha(color, opacity) {
    const match = /^#([0-9a-f]{2})([0-9a-f]{2})([0-9a-f]{2})$/i.exec(color);
    if (!match) return color;
    const [red, green, blue] = match.slice(1).map(function (part) { return parseInt(part, 16); });
    return 'rgba(' + red + ', ' + green + ', ' + blue + ', ' + opacity + ')';
}

(function () {
    if (!window.Chart) return;

    // Every chart on this site sits in an explicitly-sized wrapper div (e.g. .report-chart-wrap,
    // .donut-canvas) so it can be resized from JS (each report card sizes its own wrapper) or
    // CSS breakpoints - Chart.js only fills that wrapper's height when told not to preserve its own
    // aspect ratio instead.
    Chart.defaults.maintainAspectRatio = false;
    // Reports charts size their own wrapper from the data specifically so every category/period
    // label stays readable - never thin them out automatically.
    Chart.defaults.scales.category.ticks.autoSkip = false;

    Chart.defaults.scales.linear.ticks.callback = function (value) {
        return stashyNumber(value, Number.isInteger(value) ? 0 : 2);
    };
    Chart.defaults.plugins.tooltip.callbacks.label = function (ctx) {
        const horizontal = ctx.chart.options.indexAxis === 'y';
        const value = typeof ctx.parsed === 'object' ? (horizontal ? ctx.parsed.x : ctx.parsed.y) : ctx.parsed;
        const name = ctx.dataset.label || ctx.label || '';
        return (name ? name + ': ' : '') + stashyNumber(value, 2);
    };

    function applyTheme() {
        Chart.defaults.color = stashyCssVar('--stashy-muted');
        Chart.defaults.borderColor = stashyCssVar('--stashy-line');
        Chart.defaults.font.family = stashyCssVar('--stashy-font-body');
        Object.values(Chart.instances).forEach(function (chart) {
            chart.update();
        });
    }

    applyTheme();
    document.addEventListener('stashy:themechange', applyTheme);
    if (document.fonts) document.fonts.ready.then(applyTheme);
})();
