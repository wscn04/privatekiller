package corpus

// EXPECT: 1
// Ninth external review: the right-hand side of value := value reads the outer value (Go scope rules).
import "log"

func audit(password string) {
 value := password
 {
  value := value
  log.Print(value)
 }
}
