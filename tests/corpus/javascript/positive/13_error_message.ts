// EXPECT: 1
// An error message carries the value; errors end up in logs.
export function check(ssn: string): void {
  throw new Error(`invalid ssn ${ssn}`);
}
