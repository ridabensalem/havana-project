/** Moves the keyboard and the screen reader to what has just appeared. */
export function focusLater(find: () => HTMLElement | undefined): void {
  setTimeout(() => find()?.focus());
}
