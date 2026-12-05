package corpus

// EXPECT: 0
// `err` is the outcome of a call, not the data passed to it (open-decisions item 15).
import (
	"encoding/json"
	"io"
	"net/http"

	"go.uber.org/zap"
)

func decode(logger *zap.Logger, r *http.Request, out any) {
	body, _ := io.ReadAll(r.Body)
	err := json.Unmarshal(body, &out)
	logger.Error("decode failed", zap.Error(err))
}
