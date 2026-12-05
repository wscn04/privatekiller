// EXPECT: 0
// A harmless query parameter and the request method.
export function handler(req: Request): void {
  const { page } = req.query;
  console.log(page, req.method);
}
