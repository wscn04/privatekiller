// EXPECT: 1
// A module-level value read inside a function.
const value = process.env.STRIPE_SECRET;

function start() {
  console.log("starting with", value);
}
