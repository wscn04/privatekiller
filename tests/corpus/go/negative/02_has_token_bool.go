package corpus

// EXPECT: 0
import "github.com/sirupsen/logrus"

func validate(scopedLogger *logrus.Entry, auth string) {
	scopedLogger.WithField("http.has_token", auth != "").Warnf("token empty")
}
