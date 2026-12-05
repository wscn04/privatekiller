package corpus

// EXPECT: 1
import "go.uber.org/zap"

type User struct{ Email string }

func create(logger *zap.Logger, e string) {
	u := &User{Email: e}
	logger.Info("created", zap.Any("u", u))
}
