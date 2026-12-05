package corpus

// EXPECT: 1
// A helper returns its parameter formatted; the result is logged.
import "log"

func describe(value string) string {
	return "value=" + value
}

func login(token string) {
	log.Print(describe(token))
}
