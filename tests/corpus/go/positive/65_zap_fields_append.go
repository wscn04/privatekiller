package corpus

// EXPECT: 1
// A field appended to the slice before the call is logged too.
import "go.uber.org/zap"

func login(logger *zap.Logger, value string) {
	fields := []zap.Field{zap.String("event", "login")}
	fields = append(fields, zap.String("token", value))
	logger.Info("login", fields...)
}
