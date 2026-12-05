// EXPECT: 0
// An error message without data.
export function require(password: string): void {
  if (!password) {
    throw new Error("password is required");
  }
}
