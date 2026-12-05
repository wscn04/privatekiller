package corpus

// EXPECT: 0
import "go.uber.org/zap"

func count(logger *zap.Logger, tokens []string) {
	tokenCount := len(tokens)
	logger.Info("tokens", zap.Int("count", tokenCount))
}
