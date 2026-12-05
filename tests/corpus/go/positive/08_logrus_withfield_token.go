package corpus

// EXPECT: 1
import "github.com/sirupsen/logrus"

func check(logger *logrus.Entry, tok string) {
	logger.WithField("token", tok).Info("validated")
}
