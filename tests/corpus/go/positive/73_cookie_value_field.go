package corpus

// EXPECT: 1
// A field of an object read from the request is raw request data.
import (
	"log"
	"net/http"
)

func session(r *http.Request) {
	cookie, err := r.Cookie("session")
	if err != nil {
		return
	}
	log.Print("session ", cookie.Value)
}
