package corpus

// EXPECT: 1
// Cutting the "Bearer " prefix leaves the token itself.
import (
	"log"
	"net/http"
	"strings"
)

func auth(r *http.Request) {
	raw := strings.TrimPrefix(r.Header.Get("Authorization"), "Bearer ")
	log.Print("token ", raw)
}
