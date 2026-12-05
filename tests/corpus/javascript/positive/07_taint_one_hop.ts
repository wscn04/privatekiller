// EXPECT: 1
// One-hop taint: the sensitive value goes into an innocent variable first.
export function greet(user: { email: string }): void {
  const message = `hello ${user.email}`;
  console.log(message);
}
