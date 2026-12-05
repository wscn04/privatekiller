// EXPECT: 1
// A custom error class carries the value in its message.
export function validate(iban: string): void {
  throw new ValidationError("bad iban " + iban);
}
