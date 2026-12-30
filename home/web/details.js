// A <details> that stays as the owner left it, also after the page draws again or loads again. It starts closed.

export function keeps(el, storage, key) {
  el.open = storage.getItem(key) === "open";
  el.addEventListener("toggle", () => storage.setItem(key, el.open ? "open" : "closed"));
  return el;
}
