package corpus

// EXPECT: 1
// Fifth external review: an inner `var value Record` does not give the outer `value any` its type.
import "log/slog"
type Record struct { Password string }
func (r Record) LogValue() slog.Value { return slog.StringValue("redacted") }
func audit(r Record, password string, safe bool) {
 var value any = password
 if safe { var value Record = r; _ = value }
 slog.Info("event", slog.Any("item", value))
}
