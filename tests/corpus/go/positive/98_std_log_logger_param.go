package corpus

// EXPECT: 1
// A standard library *log.Logger under another name.
import "log"

func login(out *log.Logger, token string) {
	out.Printf("token %s", token)
}
