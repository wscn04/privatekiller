package corpus

// EXPECT: 1
// Header.Values returns every value of one header; the literal names it.
import (
	"log"
	"net/http"
)

func trace(r *http.Request) {
	log.Print(r.Header.Values("Authorization"))
}
