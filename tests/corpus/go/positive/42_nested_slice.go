// EXPECT: 1
// Synthetic regression: 42_nested_slice. No real credentials.
package corpus
import "log"
func example(password string) {
log.Print((password[:])[:])
}
