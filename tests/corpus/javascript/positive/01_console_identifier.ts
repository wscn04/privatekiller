// EXPECT: 1
// A sensitive variable passed straight to console.
export function login(username: string, password: string): void {
  console.log("login attempt", username, password);
}
