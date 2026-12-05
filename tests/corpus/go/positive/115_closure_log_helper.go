package corpus

// EXPECT: 2
// Local closures used as log helpers: the sensitive argument is logged inside the closure.
import (
	"log"

	"go.uber.org/zap"
)

func register(logger *zap.Logger, email string, cardNumber string) {
	logf := func(format string, args ...any) {
		log.Printf("register: "+format, args...)
	}
	logf("new user %s", email)

	audit := func(key string, value string) {
		logger.Info("audit", zap.String(key, value))
	}
	audit("card", cardNumber)
}
