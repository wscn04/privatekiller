package corpus

// EXPECT: 1
// A map filled element by element and logged whole.
import "go.uber.org/zap"

func audit(logger *zap.Logger, password string) {
	details := map[string]string{}
	details["user"] = "x"
	details["credential"] = password
	details["source"] = "form"
	logger.Info("audit", zap.Any("details", details))
}
