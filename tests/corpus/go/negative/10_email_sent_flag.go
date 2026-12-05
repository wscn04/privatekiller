package corpus

// EXPECT: 0
import "go.uber.org/zap"

func notify(logger *zap.Logger, sent bool) {
	logger.Info("notify", zap.Bool("email_sent", sent))
}
