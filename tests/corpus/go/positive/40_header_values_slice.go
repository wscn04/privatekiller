// EXPECT: 1
// Synthetic regression: 40_header_values_slice. No real credentials.
package corpus
import "log"
import "net/http"
func example(r *http.Request) {
log.Print(r.Header["Authorization"][:])
}
