package corpus

// EXPECT: 1
// A helper logs its parameter; the leak is where the password is passed in.
import "log"

func logValue(value string) {
	log.Print("value ", value)
}

func login(password string) {
	logValue(password)
}
