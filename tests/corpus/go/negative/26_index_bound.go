// EXPECT: 0
// Synthetic regression: 26_index_bound. No real credentials.
package corpus
import "log"
func example(password int, ids []string) {
log.Print(ids[password])
}
