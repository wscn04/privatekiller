// EXPECT: 1
// Raw request headers include cookies and authorization.
export function handler(req: Request): void {
  logger.info("headers", req.headers);
}
