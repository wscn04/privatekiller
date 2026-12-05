package corpus

// EXPECT: 1
// A panic value is printed to stderr and logged by recovery middleware.
func mustParse(token string) {
	panic("cannot parse token " + token)
}
