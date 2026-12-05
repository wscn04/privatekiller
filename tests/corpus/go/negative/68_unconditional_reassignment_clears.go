package corpus

// EXPECT: 0
// A safe value assigned on every path before the log call replaces the sensitive one.
import "log"

func login(password string, debug bool) {
	message := password
	message = "redacted"
	if debug {
		log.Print(message)
	}
	log.Print(message)
}
