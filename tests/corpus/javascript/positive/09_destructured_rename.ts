// EXPECT: 1
// Destructuring renames a sensitive field.
export function submit(form: { password: string }): void {
  const { password: secretValue } = form;
  console.log("submitting", secretValue);
}
