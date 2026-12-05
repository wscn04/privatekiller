package corpus

// EXPECT: 0
// The message of *slog.Logger.Log is not a key, whatever words it contains.
import (
	"context"
	"log/slog"
)

func reset(ctx context.Context, logger *slog.Logger, userID string) {
	logger.Log(ctx, slog.LevelInfo, "password reset requested", "user_id", userID)
}
