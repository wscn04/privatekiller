// EXPECT: 0
// The domain of an address is not the address.
export function route(email: string): void {
  const domain = email.split("@")[1];
  console.log(domain);
}
