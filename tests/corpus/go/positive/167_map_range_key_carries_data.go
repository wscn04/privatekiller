package corpus

// EXPECT: 1
// A map's range key carries data, unlike a slice index.
import "log"

func audit(password string) {
	for k := range map[string]int{password: 1} {
		log.Print(k)
	}
}
