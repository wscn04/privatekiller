// EXPECT: 1
// An Express handler logs the raw request body.
export function handler(req: Request, res: Response): void {
  console.log("payload", req.body);
  res.sendStatus(200);
}
