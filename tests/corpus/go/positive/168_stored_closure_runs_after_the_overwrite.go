package corpus

// EXPECT: 1
// A stored closure may run after the overwrite: its write still reaches the log.
import "log"

func audit(password string) {
	value := "ok"
	set := func() { value = password }
	value = "ok"
	set()
	log.Print(value)
}
