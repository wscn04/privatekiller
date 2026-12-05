// EXPECT: 1
// `||` and `??` return one of their operands, not a boolean.
export function show(password: string | undefined): void {
  console.log(password ?? "none");
}
