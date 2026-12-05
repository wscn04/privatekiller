// EXPECT: 1
// Awaited results and type assertions do not hide the property.
export async function show(getSession: () => Promise<{ token: string }>): Promise<void> {
  console.log(((await getSession()).token as string).trim());
}
