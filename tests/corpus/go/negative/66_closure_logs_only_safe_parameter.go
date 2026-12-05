package corpus

// EXPECT: 0
// The closure that logs gets an ID; the closure that gets the address does not log.
import "log"

func register(email string, userID string) {
	logID := func(id string) {
		log.Printf("user %s", id)
	}
	logID(userID)

	notify := func(address string) {
		send(address)
	}
	notify(email)
}

func send(string) {}
