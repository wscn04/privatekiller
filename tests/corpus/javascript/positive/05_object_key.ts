// EXPECT: 1
// A sensitive key in a structured log object.
export function notify(logger: Logger, address: string): void {
  logger.info({ email: address, event: "notify" }, "sent");
}
