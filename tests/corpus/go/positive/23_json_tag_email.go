package corpus

// EXPECT: 1
import "go.uber.org/zap"

type Contact struct {
	Value string `json:"email"`
}

func audit(logger *zap.Logger, c *Contact) {
	logger.Info("contact", zap.Any("contact", c))
}
