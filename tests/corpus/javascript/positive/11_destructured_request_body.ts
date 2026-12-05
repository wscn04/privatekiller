// EXPECT: 1
// The request body taken out by destructuring.
export function handler(req: Request): void {
  const { body } = req;
  logger.debug("received", body);
}
