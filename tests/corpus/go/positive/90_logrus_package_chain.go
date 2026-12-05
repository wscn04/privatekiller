package corpus

// EXPECT: 1
// logrus' package-level entry point, chained.
import "github.com/sirupsen/logrus"

func login(value string) {
	logrus.WithField("token", value).Info("login")
}
