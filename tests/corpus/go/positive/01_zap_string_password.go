package corpus

// EXPECT: 1
import "go.uber.org/zap"

func login(logger *zap.Logger, pw string) {
	logger.Info("login", zap.String("password", pw))
}
