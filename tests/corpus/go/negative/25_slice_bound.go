// EXPECT: 0
// Synthetic regression: 25_slice_bound. No real credentials.
package corpus
import "log"
func example(password int, ids []string) {
log.Print(ids[:password])
}
