// EXPECT: 0
// Synthetic regression: 22_negated_alias. No real credentials.
package corpus
import "log"
func example(password bool) {
flag := !password
log.Print(flag)
}
