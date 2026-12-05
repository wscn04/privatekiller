package corpus

// EXPECT: 0
// After an Attr the next string is a key again; the message text below is a value, not a key.
import "log/slog"

func reset(userID string) {
	slog.Info("reset", slog.String("user_id", userID), "note", "password reset requested")
}
