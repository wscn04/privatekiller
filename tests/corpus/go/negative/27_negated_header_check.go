// EXPECT: 0
// Synthetic regression: 27_negated_header_check. No real credentials.
package corpus
import "log"
import "net/http"
func example(r *http.Request) {
log.Print(!(r.Header.Get("Authorization") == ""))
}
