// EXPECT: 0
// Nothing sensitive is logged.
export function start(userId: string, count: number): void {
  console.log("starting", userId, count);
}
