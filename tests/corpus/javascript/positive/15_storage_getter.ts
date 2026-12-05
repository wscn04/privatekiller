// EXPECT: 1
// The string argument names a sensitive value.
export function debugSession(): void {
  console.log(localStorage.getItem("accessToken"));
}
