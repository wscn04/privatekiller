// EXPECT: 1
// A sensitive key nested in a log object.
export function report(logger: Logger, value: string): void {
  logger.error({ user: { cardNumber: value } }, "declined");
}
