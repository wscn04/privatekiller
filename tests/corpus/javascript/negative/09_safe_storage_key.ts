// EXPECT: 0
// The getter's argument names a harmless value.
export function theme(): void {
  console.log(localStorage.getItem("theme"));
}
