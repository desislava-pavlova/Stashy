// A very small fake page, just enough to run Stashy's own script files in Node: elements with
// attributes, data- attributes, children, closest(), the few selector shapes the scripts use,
// form controls and events that bubble. It is not a browser and not part of the app; run.js
// uses it. Add to it only what a script under test actually calls.
const fs = require('fs');
const vm = require('vm');

const camel = (name) => name.replace(/-([a-z])/g, (_, c) => c.toUpperCase());

function parseSelector(selector) {
    const match = /^([a-z]*)((?:\[[\w-]+(?:="[^"]*")?\])*)$/.exec(selector);
    if (!match) throw new Error('stub cannot parse selector: ' + selector);
    const attrs = [...match[2].matchAll(/\[([\w-]+)(?:="([^"]*)")?\]/g)].map((m) => [m[1], m[2]]);
    return { tag: match[1].toUpperCase(), attrs };
}

function matches(el, selector) {
    const { tag, attrs } = parseSelector(selector);
    if (tag && el.tagName !== tag) return false;
    return attrs.every(([name, value]) => {
        const have = el.getAttribute(name);
        return value === undefined ? have !== null : have === value;
    });
}

class Element {
    constructor(tag, attrs = {}) {
        this.tagName = tag.toUpperCase();
        this.attrs = {};
        this.dataset = {};
        this.children = [];
        this.parent = null;
        this.listeners = {};
        this.hidden = false;
        this.disabled = false;
        this.checked = false;
        this.textContent = '';
        this.className = '';
        this.form = null;
        this.selected = false;
        this._value = '';
        this.id = '';
        for (const [name, value] of Object.entries(attrs)) this.setAttribute(name, value);
    }
    setAttribute(name, value) {
        this.attrs[name] = String(value);
        if (name.startsWith('data-')) this.dataset[camel(name.slice(5))] = String(value);
        if (name === 'id') this.id = String(value);
        if (name === 'value') this._value = String(value);
    }
    getAttribute(name) { return name in this.attrs ? this.attrs[name] : null; }
    removeAttribute(name) { delete this.attrs[name]; }
    append(child) { child.parent = this; this.children.push(child); return child; }
    appendChild(child) { return this.append(child); }
    insertAdjacentElement(where, el) {
        if (where !== 'afterend') throw new Error('stub: ' + where);
        el.parent = this.parent;
        this.parent.children.splice(this.parent.children.indexOf(this) + 1, 0, el);
        return el;
    }
    addEventListener(type, fn) { (this.listeners[type] = this.listeners[type] || []).push(fn); }
    closest(selector) {
        for (let node = this; node && node.tagName; node = node.parent) if (matches(node, selector)) return node;
        return null;
    }
    descendants() { return this.children.flatMap((child) => [child, ...child.descendants()]); }
    querySelectorAll(selector) { return this.descendants().filter((el) => matches(el, selector)); }
    querySelector(selector) { return this.querySelectorAll(selector)[0] || null; }
    dispatch(type) {
        const event = { type, target: this, defaultPrevented: false, preventDefault() { this.defaultPrevented = true; } };
        for (let node = this; node; node = node.parent) (node.listeners[type] || []).forEach((fn) => fn(event));
        (this.document.listeners[type] || []).forEach((fn) => fn(event));
        return event;
    }
    get innerHTML() { return ''; }
    set innerHTML(_) { this.children = []; }
    // <select>: value, options and selectedIndex work from the options' own flags.
    get options() { return this.children.filter((child) => child.tagName === 'OPTION'); }
    get selectedIndex() { const i = this.options.findIndex((o) => o.selected); return i === -1 ? 0 : i; }
    get value() {
        if (this.tagName === 'SELECT') { const o = this.options[this.selectedIndex]; return o ? o._value : ''; }
        return this._value;
    }
    set value(v) {
        if (this.tagName === 'SELECT') {
            this.options.forEach((o) => { o.selected = o._value === String(v); });
        } else this._value = String(v);
    }
}

function makePage() {
    const document = {
        listeners: {},
        documentElement: new Element('html', { 'data-bs-theme': 'light' }),
        body: new Element('body'),
        addEventListener(type, fn) { (this.listeners[type] = this.listeners[type] || []).push(fn); },
        createElement: (tag) => { const el = new Element(tag); el.document = document; return el; },
        getElementById(id) { return this.body.descendants().find((el) => el.id === id) || null; },
        querySelectorAll(selector) { return this.body.querySelectorAll(selector); },
        querySelector(selector) { return this.body.querySelector(selector); },
    };
    const original = Element.prototype.append;
    // Every element made through add() knows its page, so dispatch() can reach document listeners.
    const add = (parent, tag, attrs = {}) => {
        const el = new Element(tag, attrs);
        el.document = document;
        original.call(parent, el);
        return el;
    };
    document.body.document = document;
    const form = (parent = document.body) => {
        const f = add(parent, 'form');
        f.elements = { namedItem: (name) => f.descendants().find((el) => el.getAttribute('name') === name) || null };
        const addControl = (tag, attrs) => { const el = add(f, tag, attrs); el.form = f; return el; };
        f.control = addControl;
        return f;
    };
    return { document, add, form };
}

function loadScript(file, globals) {
    const context = vm.createContext({ console, Intl, URLSearchParams, JSON, Math, Array, Object, Promise, ...globals });
    vm.runInContext(fs.readFileSync(file, 'utf8'), context, { filename: file });
    return context;
}

function windowFor(document) {
    return {
        matchMedia: () => ({ matches: false, addEventListener() {} }),
        confirm: () => true,
        location: {},
    };
}

module.exports = { Element, makePage, loadScript, windowFor };
