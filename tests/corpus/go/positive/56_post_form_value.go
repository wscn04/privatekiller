package corpus

// EXPECT: 1
// PostFormValue reads one form field; the literal names it.
import (
	"log"
	"net/http"
)

func login(r *http.Request) {
	log.Print("login ", r.PostFormValue("password"))
}
