package corpus

// EXPECT: 0
import "go.uber.org/zap"

func fail(logger *zap.Logger, err error) {
	logger.Error("failed", zap.Error(err))
}
