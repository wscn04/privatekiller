package corpus

// EXPECT: 1
import (
	"context"
	"log/slog"
)

type User struct{ Email string }

func audit(ctx context.Context, u User) {
	slog.InfoContext(ctx, "audit", "user", u)
}
