// EXPECT: 1
// Either branch of a conditional may be logged.
export function trace(isDebug: boolean, token: string): void {
  console.log(isDebug ? token : "hidden");
}
