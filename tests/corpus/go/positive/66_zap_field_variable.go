package corpus

// EXPECT: 1
// A field built ahead of the call.
import "go.uber.org/zap"

func login(logger *zap.Logger, value string) {
	field := zap.String("client_secret", value)
	logger.Info("login", field)
}
