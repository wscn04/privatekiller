package corpus

// EXPECT: 0
// Only the first parameter reaches the log; the password goes to the second.
import "log"

func audit(id, secretValue string) {
	_ = secretValue
	log.Print("audit ", id)
}

func login(orderID, password string) {
	audit(orderID, password)
}
