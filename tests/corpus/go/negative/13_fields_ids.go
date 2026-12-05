package corpus

// EXPECT: 0
import "github.com/sirupsen/logrus"

func mapping(logger *logrus.Entry, id int, n int) {
	logger.WithFields(logrus.Fields{"site_id": id, "count": n}).Info("mapped")
}
