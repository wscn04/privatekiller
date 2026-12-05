// EXPECT: 0
// A masking helper decides what is logged.
export function notify(email: string): void {
  console.log("notify", maskEmail(email));
}
