package corpus

// EXPECT: 0
// A closure parameter of the same name is another variable.
import "log"

func audit(password string) {
	value := password
	_ = value
	func(value string) { log.Print(value) }("ok")
}
