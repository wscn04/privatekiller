package corpus

// EXPECT: 0
// The path alone has no query string.
import (
	"log"
	"net/http"
)

func access(r *http.Request) {
	log.Print("path ", r.URL.Path)
}
