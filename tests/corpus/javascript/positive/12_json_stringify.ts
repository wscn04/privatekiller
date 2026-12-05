// EXPECT: 1
// JSON.stringify keeps the data of what it serializes.
export function save(credentials: { login: string }): void {
  console.log(JSON.stringify(credentials));
}
