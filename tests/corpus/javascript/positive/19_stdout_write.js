// EXPECT: 1
// Writing to stdout of a Node process.
function dump(apiKey) {
  process.stdout.write("key " + apiKey + "\n");
}
