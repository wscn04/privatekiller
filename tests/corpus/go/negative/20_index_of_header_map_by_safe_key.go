package corpus

// EXPECT: 0
// One harmless header picked out of the header map. The whole map is an accessor (it holds
// Authorization and Cookie), a single non-sensitive key is not.
import (
	"net/http"

	"go.uber.org/zap"
)

func trace(logger *zap.Logger, r *http.Request) {
	logger.Info("request", zap.String("request_id", r.Header["X-Request-Id"][0]))
}
