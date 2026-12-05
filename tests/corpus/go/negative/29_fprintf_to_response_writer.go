package corpus

// EXPECT: 0
// Fprintf to an HTTP response writer answers the client; it is not a log line.
import (
	"fmt"
	"net/http"
)

func issue(w http.ResponseWriter, token string) {
	fmt.Fprintf(w, `{"token":%q}`, token)
}
