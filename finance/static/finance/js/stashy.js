// Stashy page behavior on every page: the light/dark theme toggle, date pickers, and the small
// things a template asks for with a data- attribute (data-range-date, data-auto-submit,
// data-confirm, data-select-all) instead of a script of its own.
(function () {
    const STORAGE_KEY = 'stashy-theme';
    const root = document.documentElement;
    const systemDark = window.matchMedia('(prefers-color-scheme: dark)');

    function savedTheme() {
        try {
            const theme = localStorage.getItem(STORAGE_KEY);
            return theme === 'light' || theme === 'dark' ? theme : null;
        } catch (e) {
            return null;
        }
    }

    function syncToggles(theme) {
        const next = theme === 'dark' ? 'light' : 'dark';
        document.querySelectorAll('[data-theme-toggle]').forEach(function (button) {
            button.setAttribute('aria-label', 'Switch to ' + next + ' mode');
            const icon = button.querySelector('i');
            if (icon) icon.className = theme === 'dark' ? 'bi bi-sun' : 'bi bi-moon-stars';
            // A button that shows hover text has it say the same as its name.
            if (button.getAttribute('title') !== null) button.title = 'Switch to ' + next + ' mode';
        });
    }

    function applyTheme(theme) {
        root.setAttribute('data-bs-theme', theme);
        if (window.stashyThemeColor) window.stashyThemeColor(theme);
        syncToggles(theme);
        document.dispatchEvent(new CustomEvent('stashy:themechange', { detail: { theme: theme } }));
    }

    document.addEventListener('click', function (event) {
        if (!event.target.closest('[data-theme-toggle]')) return;
        const next = root.getAttribute('data-bs-theme') === 'dark' ? 'light' : 'dark';
        try {
            localStorage.setItem(STORAGE_KEY, next);
        } catch (e) {
            // Private windows can block storage; the theme still switches for this page.
        }
        applyTheme(next);
    });

    // Until someone picks a theme explicitly, follow the operating system's setting live.
    systemDark.addEventListener('change', function (event) {
        if (!savedTheme()) applyTheme(event.matches ? 'dark' : 'light');
    });

    syncToggles(root.getAttribute('data-bs-theme'));

    // A GET that answers with the parsed JSON, or null when the request failed, the server
    // answered with an error page or the reply isn't JSON. Global, for the scripts that only
    // suggest things: they then simply suggest nothing.
    window.stashyGetJson = function (url) {
        return fetch(url)
            .then(function (response) { return response.ok ? response.json() : null; })
            .catch(function () { return null; });
    };

    var dateFormat = document.body.dataset.dateFormat || 'd/m/Y';
    var firstDayOfWeek = parseInt(document.body.dataset.firstDay, 10);
    // Global so a date box added after the page loaded (the Transactions page's Edit mode)
    // gets the same picker.
    window.stashyDatepicker = function (input) {
        return flatpickr(input, {
            dateFormat: dateFormat, allowInput: true,
            locale: { firstDayOfWeek: isNaN(firstDayOfWeek) ? 1 : firstDayOfWeek },
        });
    };
    document.querySelectorAll('input[data-datepicker]').forEach(function (input) {
        window.stashyDatepicker(input);
    });

    // Typing (or picking) a Start/End date means a range of your own, so the form's Range
    // dropdown switches to "Custom range" straight away. Setting it from here fires no change
    // event, so nothing reloads: the page updates when you click Filter or Apply.
    document.querySelectorAll('input[data-range-date]').forEach(function (input) {
        var range = input.form && input.form.elements.namedItem('range');
        if (!range) return;
        ['input', 'change'].forEach(function (type) {
            input.addEventListener(type, function () {
                if (range.value !== 'custom') range.value = 'custom';
            });
        });
    });

    // data-auto-submit on a filter control sends its form as soon as the value changes, so the
    // page needs no Apply button. One listener on the document also covers a control added later.
    document.addEventListener('change', function (event) {
        const control = event.target.closest('[data-auto-submit]');
        if (control && control.form) control.form.submit();
    });

    // data-confirm="Question?" on a link or button asks first; answering Cancel stops the click.
    document.addEventListener('click', function (event) {
        const control = event.target.closest('[data-confirm]');
        if (control && !window.confirm(control.dataset.confirm)) event.preventDefault();
    });

    // data-select-all="name" on a checkbox: ticking it ticks every checkbox of that name in its
    // form, and unticking it clears them again.
    document.addEventListener('change', function (event) {
        const master = event.target.closest('[data-select-all]');
        if (!master) return;
        const boxes = (master.form || document).querySelectorAll('input[name="' + master.dataset.selectAll + '"]');
        boxes.forEach(function (box) { box.checked = master.checked; });
    });
})();
