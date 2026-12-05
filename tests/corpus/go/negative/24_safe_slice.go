// EXPECT: 0
// Synthetic regression: 24_safe_slice. No real credentials.
package corpus
import "log"
func example(ids []string) {
log.Print(ids[:])
}
