// EXPECT: 1
// String concatenation into a logger call.
export function charge(logger: Logger, cardNumber: string): void {
  logger.error("charge failed for " + cardNumber);
}
