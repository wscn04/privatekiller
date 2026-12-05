package corpus

// EXPECT: 1
import "go.uber.org/zap"

type Buyer struct{ Email string }

type Order struct {
	ID    int
	Buyer Buyer
}

func audit(logger *zap.Logger, o *Order) {
	logger.Info("order", zap.Any("order", o))
}
