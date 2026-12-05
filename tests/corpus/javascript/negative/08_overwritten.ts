// EXPECT: 0
// The sensitive value is replaced before logging.
export function show(token: string): void {
  let value = token;
  value = "redacted";
  console.log(value);
}
