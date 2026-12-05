package corpus

// EXPECT: 1
import "go.uber.org/zap"

func login(logger *zap.Logger, form map[string]string) {
	logger.Info("login", zap.String("v", form["password"]))
}
