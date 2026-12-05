// EXPECT: 1
// Synthetic regression: 41_slice_alias. No real credentials.
package corpus
import "log"
func example(password string) {
part := password[:]
log.Print(part)
}
