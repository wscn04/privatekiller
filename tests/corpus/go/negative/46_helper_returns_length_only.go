package corpus

// EXPECT: 0
// The helper's result is derived from its parameter's length only.
import "log"

func size(value string) int {
	return len(value)
}

func login(password string) {
	log.Print("length ", size(password))
}
