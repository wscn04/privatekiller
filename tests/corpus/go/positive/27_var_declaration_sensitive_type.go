package corpus

// EXPECT: 1
import "go.uber.org/zap"

type CreditCard struct{ Number string }

func charge(logger *zap.Logger) {
	var card CreditCard
	logger.Info("charge", zap.Any("card", card))
}
