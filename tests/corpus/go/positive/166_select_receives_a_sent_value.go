package corpus

// EXPECT: 1
// case v := <-ch receives what ch <- password sent.
import "log"

func audit(password string) {
	ch := make(chan string, 1)
	ch <- password
	select {
	case v := <-ch:
		log.Print(v)
	}
}
