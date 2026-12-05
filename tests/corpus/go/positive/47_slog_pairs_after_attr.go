package corpus

// EXPECT: 1
// An Attr takes one argument slot, so the alternating key/value pairs restart after it.
import "log/slog"

func login(secret string) {
	slog.Info("login", slog.Int("attempt", 1), "value", secret)
}
