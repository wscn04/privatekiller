package corpus

// EXPECT: 1
// Three plain copies before the sink.
import "log"

func copyChain(password string) {
	first := password
	second := first
	third := second
	log.Print(third)
}
