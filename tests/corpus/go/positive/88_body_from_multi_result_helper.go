package corpus

// EXPECT: 1
// The same helper's body position is logged.
import (
	"io"
	"log"
	"net/http"
)

func validate(resp *http.Response) (int, []byte, error) {
	body, err := io.ReadAll(resp.Body)
	return resp.StatusCode, body, err
}

func check(resp *http.Response) {
	_, payload, _ := validate(resp)
	log.Printf("upstream said %s", payload)
}
