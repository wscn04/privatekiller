package corpus

// EXPECT: 0
// Eighth external review: the inner value is a fresh empty string, not the outer password.
import "log"

func audit(password string) {
 value := password
 {
  var value string
  log.Print(value)
 }
 _ = value
}
