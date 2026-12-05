package corpus

// EXPECT: 1
// strings.Cut returns the parts around the separator; the part after "Bearer " is the token.
import (
	"log"
	"net/http"
	"strings"
)

func auth(r *http.Request) {
	_, rest, _ := strings.Cut(r.Header.Get("Authorization"), " ")
	log.Print("credential ", rest)
}
