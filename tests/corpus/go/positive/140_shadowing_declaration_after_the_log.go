package corpus

// EXPECT: 1
// Fifth external review: a later inner declaration does not give the earlier use its type.
import "log/slog"
type Record struct { Password string }
func (r Record) LogValue() slog.Value { return slog.StringValue("redacted") }
func audit(r Record, password string, safe bool) {
 var value any = password
 slog.Info("event", slog.Any("item", value))
 if safe { var value Record = r; _ = value }
}
