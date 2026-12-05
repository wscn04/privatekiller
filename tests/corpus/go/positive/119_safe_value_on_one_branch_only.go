package corpus

// EXPECT: 2
// A safe value assigned on one branch does not clear the sensitive one on the other path.
import "log"

func login(password string, debug bool) {
	message := password
	if debug {
		message = "redacted"
	}
	log.Print(message)
}

func charge(cardNumber string, kind int) {
	detail := cardNumber
	switch kind {
	case 1:
		detail = "card"
	}
	log.Print(detail)
}
