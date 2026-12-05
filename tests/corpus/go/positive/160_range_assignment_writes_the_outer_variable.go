package corpus

// EXPECT: 1
// Tenth external review: for _, value = range assigns the existing value; only := declares loop variables.
import "log"

func audit(password string) {
    value := "ok"
    for _, value = range []string{password} {}
    log.Print(value)
}
