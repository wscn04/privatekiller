package corpus

// EXPECT: 0
// Fifth external review: a plain copy into an `any` variable keeps the evidence.
import "log/slog"
type Record struct { Password string }
func (r Record) LogValue() slog.Value { return slog.StringValue("redacted") }
func audit(r Record) {
 var value any = r
 slog.Info("event", slog.Any("item", value))
}
