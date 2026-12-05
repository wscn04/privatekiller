package corpus

// EXPECT: 1
// A slog.Attr built with slog.String counts as one key/value pair; its key names the value.
import "log/slog"

func login(token string) {
	slog.Info("login", slog.String("token", token))
}
