// EXPECT: 1
// A getter whose string argument names a credential.
export function handler(req: Request): void {
  console.log(req.get("authorization"));
}
