package corpus

// EXPECT: 1
// Tenth external review: the update statement runs after the body, so the first pass logs the password.
import "log"

func audit(password string) {
    value := password
    for value := value; len(value) > 0; value = "" {
        log.Print(value)
    }
}
