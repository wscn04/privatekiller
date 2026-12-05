package corpus

// EXPECT: 1
// Seventh external review: a lone value in a key slot is written as !BADKEY, whatever makes it sensitive.
import "log/slog"

func audit(password string) {
 value := password
 slog.Info("event", value)
}
