package corpus

// EXPECT: 1
// Fields collected in a slice and spread into the call are logged like inline fields; the key
// names the value.
import "go.uber.org/zap"

func login(logger *zap.Logger, input string) {
	fields := []zap.Field{zap.String("user", "x"), zap.String("password", input)}
	logger.Info("login", fields...)
}
