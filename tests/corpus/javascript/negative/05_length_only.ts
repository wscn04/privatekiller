// EXPECT: 0
// Only the length of the value is logged.
export function check(password: string): void {
  console.log("password length", password.length);
}
