package corpus

// EXPECT: 0
// Tenth external review: for _, value := range declares a new value; the outer one stays safe.
import "log"

func audit(password string) {
    value := "ok"
    for _, value := range []string{password} { _ = value }
    log.Print(value)
}
