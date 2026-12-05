// EXPECT: 1
// Synthetic regression: 44_go_header. No real credentials.
package corpus
import "log"
import "net/http"
func example(r *http.Request) {
go log.Print(r.Header.Get("Authorization"))
}
