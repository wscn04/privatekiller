package corpus

// EXPECT: 1
// Two levels of helpers before the log call.
import "log"

func write(line string) {
	log.Print(line)
}

func audit(event, detail string) {
	write(event + ": " + detail)
}

func login(email string) {
	audit("login", email)
}
