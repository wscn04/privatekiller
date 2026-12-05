package corpus

// EXPECT: 1
// A closure's assignment changes the outer variable the function logs afterwards.
import "log"

func audit(password string) {
	value := "ok"
	func() { value = password }()
	log.Print(value)
}
