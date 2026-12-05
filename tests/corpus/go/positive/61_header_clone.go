package corpus

// EXPECT: 1
// A cloned header map still holds Authorization and Cookie.
import (
	"log"
	"net/http"
)

func snapshot(r *http.Request) {
	log.Print(r.Header.Clone())
}
