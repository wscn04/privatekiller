// EXPECT: 1
// A React component logs a sensitive property of its props.
export function Profile({ user }: { user: { name: string; email: string } }) {
  console.debug("rendering profile", user.email);
  return <div>{user.name}</div>;
}
