// EXPECT: 1
// Two hops through plain copies.
function audit(session) {
  const value = session.accessToken;
  const copy = value;
  console.warn("audit", copy);
}
