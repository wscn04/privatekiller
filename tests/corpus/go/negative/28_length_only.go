// EXPECT: 0
// Synthetic regression: 28_length_only. No real credentials.
package corpus
import "log"
func example(password string) {
log.Print(len(password))
}
