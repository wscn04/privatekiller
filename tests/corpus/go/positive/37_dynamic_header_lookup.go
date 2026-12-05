package corpus

// EXPECT: 1
// A dynamic header key may select Authorization or Cookie, so the accessor stays sensitive.
import (
	"net/http"

	"go.uber.org/zap"
)

func trace(logger *zap.Logger, r *http.Request, headerName string) {
	logger.Info("request", zap.String("header", r.Header[headerName][0]))
}
