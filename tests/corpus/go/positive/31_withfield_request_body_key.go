package corpus

// EXPECT: 1
import "github.com/sirupsen/logrus"

func respond(logger *logrus.Entry, requestBody string) {
	logger.WithField("http.request_body", parseBody(requestBody, "application/json")).Info("request")
}
