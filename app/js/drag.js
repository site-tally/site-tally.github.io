// Moving something by holding it. A mouse lifts it as soon as it moves. A finger has to rest on it
// first: one that moves at once is scrolling. These are pointer events and not the browser's own
// drag and drop, which phones do not have and which the app for Windows would lose to its window.

import { h } from './ui.js';

const HOLD = 300; // ms
const SLACK = 12; // px that a resting finger or a click may move

/**
 * Whatever matches `what` inside `root` can be dragged to anything on the page with data-to.
 * lift(element)          it is in the hand now. Returns the text that goes along with the pointer
 * tap(element)           it was held for a while and let go in the same place
 * drop(element, target)  target is null if it was let go over nothing
 */
export function draggable(root, what, { lift, tap, drop }) {
  let press = null; // what is being held, from the first touch on
  let handled = false; // the click that may follow has been dealt with

  const under = ({ clientX, clientY }) => document.elementFromPoint(clientX, clientY)?.closest('[data-to]') ?? null;

  function start() {
    const { element, down } = press;
    press.shadow = h('div', { id: 'shadow', class: down.pointerType }, h('span', {}, lift(element)));
    document.body.append(press.shadow);
    element.setPointerCapture(down.pointerId); // goes on outside the window
    press.first = under(down);
    carry(down);
  }

  function carry(event) {
    // What lies under the pointer from the beginning is no target until the pointer has left it once:
    // the places to go to appear in that moment, and one of them may appear right there.
    let target = under(event);
    if (target !== press.first) press.first = null;
    if (press.first) target = null;
    if (target !== press.target) {
      press.target?.classList.remove('over');
      target?.classList.add('over');
      press.target = target;
    }
    press.shadow.style.transform = `translate(${event.clientX}px, ${event.clientY}px)`;
  }

  function move(event) {
    press.moved ||= Math.hypot(event.clientX - press.down.clientX, event.clientY - press.down.clientY) > SLACK;
    if (!press.shadow && press.moved) {
      if (press.timer) { end(); return; }
      start();
    }
    if (press.shadow) carry(event);
  }

  /** Lets go. Returns what was in the hand, if it had been lifted. */
  function end() {
    const { timer, shadow, target, watching } = press;
    const last = press;
    press = null;
    clearTimeout(timer);
    watching.abort();
    shadow?.remove();
    target?.classList.remove('over');
    handled = Boolean(shadow);
    return handled && last;
  }

  function cancel() {
    const last = end();
    if (last) drop(last.element, null);
  }

  root.addEventListener('pointerdown', (down) => {
    if (!down.isPrimary) return;
    if (press) cancel(); // it was let go where nobody could see it
    handled = false;
    const element = down.target.closest(what);
    if (!element || down.button !== 0) return;
    const watching = new AbortController();
    press = { element, down, watching, timer: down.pointerType !== 'mouse' && setTimeout(start, HOLD) };
    const watch = (type, work) => addEventListener(type, (event) => { if (event.pointerId === down.pointerId) work(event); }, { signal: watching.signal });
    watch('pointermove', move);
    watch('pointercancel', cancel);
    watch('pointerup', () => {
      const last = end();
      if (last.moved) drop(last.element, last.target); else if (last) tap(last.element);
    });
    addEventListener('keydown', (event) => { if (event.key === 'Escape') cancel(); }, { signal: watching.signal });
  });
  root.addEventListener('click', (event) => {
    if (handled && event.detail) event.stopPropagation();
    handled = false;
  }, true);
  root.addEventListener('contextmenu', (event) => { if (press) event.preventDefault(); });
  root.addEventListener('touchmove', (event) => { if (press?.shadow) event.preventDefault(); }, { passive: false }); // no scrolling
}
