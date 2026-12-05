// EXPECT: 1
// A string index names a sensitive field.
export function inspect(data: Record<string, string>): void {
  console.log(data["password"]);
}
