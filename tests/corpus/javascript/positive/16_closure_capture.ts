// EXPECT: 1
// A callback reads a variable of the function around it.
export function bind(button: HTMLButtonElement, user: { password: string }): void {
  const value = user.password;
  button.addEventListener("click", () => console.log(value));
}
