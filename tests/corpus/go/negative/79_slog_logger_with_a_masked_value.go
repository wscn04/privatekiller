package corpus

// EXPECT: 0
// Fifth external review: a *slog.Logger resolves LogValue.
import "log/slog"
type Record struct { Password string }
func (r Record) LogValue() slog.Value { return slog.StringValue("redacted") }
func audit(logger *slog.Logger, r Record) {
 logger.Info("event", r)
}
