// EXPECT: 0
// A justified suppression.
export function fixture(token: string): void {
  // privatekiller-ignore: test token of the local mock server
  console.log(token);
}
