// EXPECT: 1
// Appending with += keeps the sensitive part.
export function describe(email: string): void {
  let line = "user ";
  line += email;
  console.log(line);
}
