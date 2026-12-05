package corpus

// EXPECT: 1
import "go.uber.org/zap"

func scope(logger *zap.Logger, e string) {
	logger.With(zap.String("email", e)).Info("scoped")
}
