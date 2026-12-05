package corpus

// EXPECT: 1
// Shape from an auth service: *slog.Logger.Log(ctx, level, msg, attrs...) with a response body.
import (
	"context"
	"log/slog"
)

type client struct{ logger *slog.Logger }

func (c *client) fail(ctx context.Context, body []byte) {
	c.logger.Log(ctx, slog.LevelWarn, "could not execute request", slog.String("response_body", string(body)))
}
