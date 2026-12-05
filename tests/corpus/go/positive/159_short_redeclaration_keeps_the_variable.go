package corpus

// EXPECT: 1
// Ninth external review: value, count := value, 1 declares only count; value is the earlier variable.
import "log"

func audit(password string) {
 value := password
 value, count := value, 1
 _ = count
 log.Print(value)
}
