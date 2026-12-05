// EXPECT: 1
// A shorthand property names the value it logs.
export function verify(logger: Logger, phone: string): void {
  logger.warn({ phone }, "verification failed");
}
