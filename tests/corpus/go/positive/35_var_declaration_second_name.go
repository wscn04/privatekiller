package corpus

// EXPECT: 1
// A `var` declaration with several names pairs each name with its value; the leak is in the second.
import "go.uber.org/zap"

func login(logger *zap.Logger, password string) {
	var attempt, candidate = 1, password
	logger.Info("login", zap.Int("attempt", attempt), zap.String("check", candidate))
}
