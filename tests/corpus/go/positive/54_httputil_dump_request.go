package corpus

// EXPECT: 1
// DumpRequest serialises the whole request: headers, cookies and, with body=true, the body.
import (
	"log"
	"net/http"
	"net/http/httputil"
)

func debug(r *http.Request) {
	dump, _ := httputil.DumpRequest(r, true)
	log.Printf("request: %s", dump)
}
