// EXPECT: 1
// Synthetic regression: 38_secret_slice. No real credentials.
package corpus
import "log"
func example(password string) {
log.Print(password[:])
}
