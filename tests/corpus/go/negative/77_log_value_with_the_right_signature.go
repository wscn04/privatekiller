package corpus

// EXPECT: 0
// Fifth external review: LogValue() slog.Value implements slog.LogValuer.
import "log/slog"
type Record struct { Password string }
func (r Record) LogValue() slog.Value { return slog.StringValue("redacted") }
func audit(r Record) {
 slog.Info("event", slog.Any("item", r))
}
