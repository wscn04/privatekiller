package corpus

// EXPECT: 0
// Only the boolean result of BasicAuth is logged.
import (
	"log"
	"net/http"
)

func auth(r *http.Request) {
	_, _, present := r.BasicAuth()
	log.Print("basic auth present ", present)
}
