// EXPECT: 0
// Synthetic regression: 23_safe_header_slice. No real credentials.
package corpus
import "log"
import "net/http"
func example(r *http.Request) {
log.Print(r.Header.Get("X-Request-Id")[:])
}
