package corpus

// EXPECT: 0
// Sixth external review: a named result does not change the LogValue signature.
import "log/slog"
type Record struct { Password string }
func (r Record) LogValue() (result slog.Value) { return slog.StringValue("redacted") }
func audit(r Record) {
 slog.Info("event", slog.Any("item", r))
}
