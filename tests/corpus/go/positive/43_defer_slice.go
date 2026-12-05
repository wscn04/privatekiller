// EXPECT: 1
// Synthetic regression: 43_defer_slice. No real credentials.
package corpus
import "log"
func example(password string) {
defer log.Print(password[:])
}
