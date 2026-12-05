package corpus

// EXPECT: 1
// The full request URL carries the query string, which may hold `token=`.
import (
	"net/http"

	"go.uber.org/zap"
)

func access(logger *zap.Logger, r *http.Request) {
	logger.Info("request", zap.Stringer("url", r.URL))
}
