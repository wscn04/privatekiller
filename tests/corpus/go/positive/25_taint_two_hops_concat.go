package corpus

// EXPECT: 1
import "go.uber.org/zap"

func pay(logger *zap.Logger, cvv string) {
	part := "cvv=" + cvv
	msg := "debug: " + part
	logger.Info(msg)
}
