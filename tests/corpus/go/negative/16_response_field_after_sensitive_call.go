package corpus

// EXPECT: 0
// The status code of a response does not inherit the e-mail passed in the request.
import (
	"net/http"

	"go.uber.org/zap"
)

type Invite struct{ Email string }

func send(url, email string) (*http.Response, error) { return nil, nil }

func notify(logger *zap.Logger, invite *Invite) {
	email := invite.Email
	resp, err := send("https://example.invalid", email)
	if err != nil {
		return
	}
	logger.Info("sent", zap.Any("status", resp.StatusCode))
}
