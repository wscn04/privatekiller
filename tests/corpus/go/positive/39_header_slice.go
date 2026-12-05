// EXPECT: 1
// Synthetic regression: 39_header_slice. No real credentials.
package corpus
import "log"
import "net/http"
func example(r *http.Request) {
log.Print(r.Header.Get("Authorization")[:])
}
