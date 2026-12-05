// EXPECT: 1
// A loop variable holds elements of a sensitive collection.
export function each(emails: string[]): void {
  for (const entry of emails) {
    console.log(entry);
  }
}
