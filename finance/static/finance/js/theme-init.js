// Sets the light or dark theme before the page paints, so there is no flash of the wrong
// colors. It must stay a plain script in <head> (not deferred, not folded into stashy.js, which
// loads at the end of <body>); stashy.js does the rest of the theme switching.
(function () {
    var theme;
    try { theme = localStorage.getItem('stashy-theme'); } catch (e) {}
    if (theme !== 'light' && theme !== 'dark') {
        theme = window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
    }
    document.documentElement.setAttribute('data-bs-theme', theme);
})();
