package corpus

// EXPECT: 1
import "go.uber.org/zap"

func pay(logger *zap.Logger, password string) {
	text := password
	text += " suffix"
	logger.Info(text)
}
