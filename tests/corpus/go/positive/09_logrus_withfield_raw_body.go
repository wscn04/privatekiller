package corpus

// EXPECT: 1
import (
	"io"
	"net/http"

	"github.com/sirupsen/logrus"
)

func respond(logger *logrus.Entry, r *http.Request) {
	bodyBytes, err := io.ReadAll(r.Body)
	if err != nil {
		return
	}
	body := string(bodyBytes)
	logger.WithField("payload", body).Info("request")
}
