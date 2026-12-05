package corpus

// EXPECT: 1
import "github.com/sirupsen/logrus"

type User struct{ Email string }

func done(scopedLogger *logrus.Entry, record *User) {
	scopedLogger.Infof("done %v", record)
}
