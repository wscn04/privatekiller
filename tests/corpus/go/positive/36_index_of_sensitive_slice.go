package corpus

// EXPECT: 1
// Indexing a sensitive collection yields a sensitive element.
import "go.uber.org/zap"

func rotate(logger *zap.Logger, apiKeys []string) {
	logger.Info("rotating", zap.String("current", apiKeys[0]))
}
