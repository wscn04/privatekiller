package corpus

// EXPECT: 1
// A logger taken from the request context.
import (
	"context"

	"go.uber.org/zap"

	"example.com/ctxlog"
)

func login(ctx context.Context, value string) {
	ctxlog.FromContext(ctx).Info("login", zap.String("token", value))
}
