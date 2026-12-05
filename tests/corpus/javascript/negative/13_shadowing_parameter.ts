// EXPECT: 0
// A callback's own parameter is not the outer variable.
export function show(user: { password: string }, names: string[]): void {
  const value = user.password;
  names.forEach((value) => console.log(value));
}
