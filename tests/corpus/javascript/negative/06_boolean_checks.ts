// EXPECT: 0
// Comparisons and type checks yield booleans and type names, not the value.
export function check(token: string | undefined, secret: unknown, password: string): void {
  console.log(token === undefined, !password, typeof secret);
}
