package corpus

// EXPECT: 1
import "go.uber.org/zap"

type User struct {
	Email string
	ID    int
}

func audit(logger *zap.Logger, u User) {
	logger.Info("user", zap.Any("user", u))
}
