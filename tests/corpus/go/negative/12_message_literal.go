package corpus

// EXPECT: 0
import "go.uber.org/zap"

func reset(logger *zap.Logger) {
	logger.Info("password reset email sent")
}
