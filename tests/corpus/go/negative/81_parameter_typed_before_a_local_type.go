package corpus

// EXPECT: 0
// A parameter's type is resolved at the signature: the body's own Record comes later.
import "log/slog"
type Record struct { Password string }
func (r Record) LogValue() slog.Value { return slog.StringValue("redacted") }
func audit(r Record) {
 type Record struct { Password string }
 _ = Record{}
 slog.Info("event", slog.Any("item", r))
}
