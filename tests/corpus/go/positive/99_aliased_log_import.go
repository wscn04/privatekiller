package corpus

// EXPECT: 1
// The standard logger imported under an alias.
import stdlog "log"

func login(token string) {
	stdlog.Printf("token %s", token)
}
