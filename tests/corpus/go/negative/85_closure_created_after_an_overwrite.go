package corpus

// EXPECT: 0
// The closure is created after the password was overwritten and never sees it.
import "log"

func audit(password string) {
	value := password
	value = "ok"
	func() { log.Print(value) }()
}
