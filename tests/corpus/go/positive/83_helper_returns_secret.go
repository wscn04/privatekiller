package corpus

// EXPECT: 1
// A helper reads the bearer token itself and returns it.
import (
	"log"
	"net/http"
	"strings"
)

func bearer(r *http.Request) string {
	return strings.TrimPrefix(r.Header.Get("Authorization"), "Bearer ")
}

func handle(r *http.Request) {
	value := bearer(r)
	log.Print("caller ", value)
}
