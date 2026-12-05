package corpus

// EXPECT: 0
// A literal, harmless query key.
import (
	"log"
	"net/http"
)

func page(r *http.Request) {
	log.Print("page ", r.URL.Query().Get("page"))
}
