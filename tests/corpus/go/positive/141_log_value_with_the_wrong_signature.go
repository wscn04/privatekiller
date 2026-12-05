package corpus

// EXPECT: 1
// Fifth external review: LogValue() string does not implement slog.LogValuer.
import "log/slog"
type Record struct { Password string }
func (r Record) LogValue() string { return "redacted" }
func audit(r Record) {
 slog.Info("event", slog.Any("item", r))
}
