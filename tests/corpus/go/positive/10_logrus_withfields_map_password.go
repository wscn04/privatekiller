package corpus

// EXPECT: 1
import "github.com/sirupsen/logrus"

func login(logger *logrus.Entry, pw string, id int) {
	logger.WithFields(logrus.Fields{"password": pw, "id": id}).Info("login")
}
