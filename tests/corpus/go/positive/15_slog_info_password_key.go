package corpus

// EXPECT: 1
import "log/slog"

func login(pw string) {
	slog.Info("login attempt", "password", pw)
}
