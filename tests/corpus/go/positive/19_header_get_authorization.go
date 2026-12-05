package corpus

// EXPECT: 1
import (
	"net/http"

	"go.uber.org/zap"
)

func check(logger *zap.Logger, r *http.Request) {
	logger.Info("auth", zap.String("auth", r.Header.Get("Authorization")))
}
