package corpus

// EXPECT: 0
// A method named Info on a type that is not a logger.
type metrics struct{}

func (metrics) Info(value string) {}

func record(m metrics, token string) {
	m.Info(token)
}
