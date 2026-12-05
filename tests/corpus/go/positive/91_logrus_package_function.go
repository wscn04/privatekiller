package corpus

// EXPECT: 1
// logrus' package-level Infof.
import "github.com/sirupsen/logrus"

func login(apiKey string) {
	logrus.Infof("key=%s", apiKey)
}
