// EXPECT: 0
// `info` and `error` on objects that are not loggers.
export function render(catalog: Catalog, dialog: Dialog, password: string): void {
  catalog.info(password);
  dialog.error(password);
}
