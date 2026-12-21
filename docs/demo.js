// Demo only: there is no Stashy running behind these pages, so anything
// that would save, load or open a page that isn't here says so instead.
(function () {
    var note, timer;

    function notInDemo() {
        if (!note) {
            note = document.createElement('div');
            note.setAttribute('role', 'status');
            note.style.cssText = 'position:fixed;left:50%;bottom:24px;transform:translateX(-50%);' +
                'z-index:2000;background:#1d3a2c;color:#fff;padding:10px 18px;border-radius:999px;' +
                'box-shadow:0 6px 24px rgba(0,0,0,.35);font-size:14px;white-space:nowrap';
            note.textContent = 'This is a demo: that part only works in the real app.';
            document.body.appendChild(note);
        }
        note.hidden = false;
        clearTimeout(timer);
        timer = setTimeout(function () { note.hidden = true; }, 2600);
    }

    function block(event) {
        event.preventDefault();
        event.stopImmediatePropagation();
        notInDemo();
    }

    // Capture phase, so these run before the app's own listeners.
    window.addEventListener('click', function (event) {
        if (event.target.closest('[data-demo-off], #edit-mode-toggle')) block(event);
    }, true);
    window.addEventListener('submit', block, true);
    // form.submit() (the filters that send themselves) fires no event.
    HTMLFormElement.prototype.submit = notInDemo;
    window.fetch = function () { return Promise.reject(new Error('demo')); };
})();
