package corpus

// EXPECT: 1
// A dynamic key into the query values may select `token` or `access_token`.
import (
	"log"
	"net/http"
)

func param(r *http.Request, name string) {
	log.Print(r.URL.Query().Get(name))
}
