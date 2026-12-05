// EXPECT: 0
// Synthetic regression: 21_boolean_negation. No real credentials.
package corpus
import "log"
func example(password bool) {
log.Print(!password)
}
