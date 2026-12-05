package corpus

// EXPECT: 1
// A logrus entry passed as a parameter named e.
import "github.com/sirupsen/logrus"

func login(e *logrus.Entry, token string) {
	e.Infof("token %s", token)
}
