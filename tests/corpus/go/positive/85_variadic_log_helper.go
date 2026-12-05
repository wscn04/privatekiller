package corpus

// EXPECT: 1
// A printf-style wrapper forwards its variadic arguments to the logger.
import "log"

func logf(format string, args ...interface{}) {
	log.Printf(format, args...)
}

func login(user, password string) {
	logf("login %s %s", user, password)
}
