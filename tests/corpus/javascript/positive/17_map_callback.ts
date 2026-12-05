// EXPECT: 1
// Mapping objects to a sensitive field before logging.
export function list(users: { email: string }[]): void {
  console.table(users.map((user) => user.email));
}
