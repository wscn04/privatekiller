package corpus

// EXPECT: 1
// A goroutine's closure reads the outer variable when it runs.
import "log"

func audit(password string) {
	value := password
	go func() { log.Print(value) }()
}
