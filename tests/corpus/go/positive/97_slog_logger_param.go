package corpus

// EXPECT: 1
// A *slog.Logger method call: key/value pairs after the message.
import "log/slog"

func login(sl *slog.Logger, value string) {
	sl.Info("login", "password", value)
}
