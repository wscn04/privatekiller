package corpus

// EXPECT: 1
// Fifth external review: the masked value is assigned on one path only; the other logs the password.
import "log/slog"
type Record struct { Password string }
func (r Record) LogValue() slog.Value { return slog.StringValue("redacted") }
func audit(r Record, password string, safe bool) {
 var value any = password
 if safe { value = r }
 slog.Info("event", slog.Any("item", value))
}
