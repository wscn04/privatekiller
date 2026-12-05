package corpus

// EXPECT: 1
// A closure reads the variables of the function around it.
import "log"

func audit(password string) {
	value := password
	f := func() { log.Print(value) }
	f()
}
