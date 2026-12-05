package corpus

// EXPECT: 0
// A field slice with identifiers only.
import "go.uber.org/zap"

func served(logger *zap.Logger, requestID string, status int) {
	fields := []zap.Field{zap.String("request_id", requestID)}
	fields = append(fields, zap.Int("status", status))
	logger.Info("served", fields...)
}
