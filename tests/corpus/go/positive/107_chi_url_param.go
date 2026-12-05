package corpus

// EXPECT: 1
// chi: a URL parameter named by the literal.
import (
	"log"
	"net/http"

	"github.com/go-chi/chi/v5"
)

func handler(w http.ResponseWriter, r *http.Request) {
	log.Print("reset ", chi.URLParam(r, "token"))
}
