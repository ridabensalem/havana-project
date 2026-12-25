/*
 * Small viewer for the reference screens in this folder. Not application code.
 *
 * Each screen has a <x-dc> template and a Component class in a <script type="text/x-dc">.
 *   {{ path }}                          value returned by renderVals()
 *   <sc-for list="{{xs}}" as="x">       repeat the children for each item
 *   <sc-if value="{{flag}}">            show the children when the value is truthy
 *   onClick / onChange / onMouseEnter   handlers returned by renderVals()
 */
(() => {
  'use strict';

  class DCLogic {
    constructor() { this.props = {}; this.state = {}; }
    setState(patch) {
      this.state = { ...this.state, ...(typeof patch === 'function' ? patch(this.state) : patch) };
      this.update?.();
    }
    forceUpdate() { this.update?.(); }
  }

  const HOLE = /\{\{\s*([^}]+?)\s*\}\}/g;
  const WHOLE = /^\s*\{\{\s*([^}]+?)\s*\}\}\s*$/;
  const EVENTS = { onclick: 'click', onchange: 'change', oninput: 'input', onmouseenter: 'mouseenter' };

  const lookup = (path, scope) => {
    if (path === 'true') return true;
    if (path === 'false') return false;
    return path.split('.').reduce((value, key) => value?.[key], scope);
  };
  const fill = (text, scope) => text.replace(HOLE, (_, path) => lookup(path, scope) ?? '');
  const value = (text, scope) => {
    const whole = text.match(WHOLE);
    return whole ? lookup(whole[1], scope) : fill(text, scope);
  };

  /* Turn template nodes into a flat list of { key, source, scope } for one parent. */
  let ids = 0;
  const idOf = new WeakMap();
  const id = (node) => { if (!idOf.has(node)) idOf.set(node, ++ids); return idOf.get(node); };

  const expand = (nodes, scope, prefix = '') => {
    const out = [];
    for (const node of nodes) {
      const tag = node.nodeType === 1 ? node.localName : '';
      if (tag === 'sc-if') {
        if (value(node.getAttribute('value'), scope)) out.push(...expand(node.childNodes, scope, prefix));
      } else if (tag === 'sc-for') {
        const items = value(node.getAttribute('list'), scope) || [];
        items.forEach((item, i) => out.push(...expand(
          node.childNodes, { ...scope, [node.getAttribute('as')]: item, $index: i }, `${prefix}${id(node)}:${i}/`)));
      } else if (node.nodeType === 1 || node.nodeType === 3) {
        out.push({ key: prefix + id(node), source: node, scope });
      }
    }
    return out;
  };

  const paint = (el, source, scope, isNew) => {
    for (const { name, value: raw } of source.attributes) {
      if (name.startsWith('hint-')) continue;
      if (EVENTS[name]) {
        el.__on ??= {};
        const type = EVENTS[name];
        if (!el.__on[type]) el.addEventListener(type, (event) => el.__on[type]?.(event));
        el.__on[type] = value(raw, scope);
      } else if (name === 'defaultvalue') {
        if (isNew) el.value = value(raw, scope) ?? '';
      } else if (name === 'defaultchecked') {
        if (isNew) el.checked = !!value(raw, scope);
      } else if (name === 'checked') {
        el.checked = !!value(raw, scope);
      } else {
        const next = String(value(raw, scope) ?? '');
        if (el.getAttribute(name) !== next) el.setAttribute(name, next);
      }
    }
  };

  const render = (parent, templateNodes, scope) => {
    const old = parent.__kids ?? new Map();
    const kids = new Map();
    let cursor = parent.firstChild;
    for (const { key, source, scope: inner } of expand(templateNodes, scope)) {
      let node = old.get(key);
      const isNew = !node;
      if (isNew) node = source.nodeType === 3 ? document.createTextNode('') : source.cloneNode(false);
      if (isNew && source.nodeType === 1) {
        for (const { name } of [...node.attributes]) {
          if (EVENTS[name] || name.startsWith('hint-') || name.startsWith('default')) node.removeAttribute(name);
        }
      }
      if (source.nodeType === 3) {
        const text = fill(source.data, inner);
        if (node.data !== text) node.data = text;
      } else {
        render(node, source.childNodes, inner);
        paint(node, source, inner, isNew);
      }
      kids.set(key, node);
      if (node === cursor) cursor = cursor.nextSibling;
      else parent.insertBefore(node, cursor);
    }
    for (const [key, node] of old) if (!kids.has(key)) node.remove();
    parent.__kids = kids;
  };

  document.addEventListener('DOMContentLoaded', () => {
    const template = document.querySelector('x-dc');
    const code = document.querySelector('script[data-dc-script]').textContent;
    template.remove();
    const helmet = template.querySelector('helmet');
    document.head.append(...helmet.childNodes);
    helmet.remove();

    const Component = new Function('DCLogic', `${code}\nreturn Component;`)(DCLogic);
    const component = new Component();
    const root = document.createElement('div');
    document.body.prepend(root);
    component.update = () => render(root, template.childNodes, component.renderVals());
    component.update();
    document.documentElement.dataset.ready = 'true';
  });
})();
