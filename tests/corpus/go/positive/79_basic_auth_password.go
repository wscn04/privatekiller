package corpus

// EXPECT: 1
// BasicAuth returns user, password, ok: every result but the last carries data.
import (
	"log"
	"net/http"
)

func auth(r *http.Request) {
	user, second, _ := r.BasicAuth()
	log.Print("basic auth ", user, second)
}
