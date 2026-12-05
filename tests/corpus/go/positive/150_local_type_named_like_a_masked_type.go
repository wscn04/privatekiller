package corpus

// EXPECT: 1
// Sixth external review: a local type is a new type; it has none of the package type's methods.
import "log/slog"
type Record struct { Password string }
func (r Record) LogValue() slog.Value { return slog.StringValue("redacted") }
func audit(password string) {
 type Record struct { Password string }
 var r Record
 r.Password = password
 slog.Info("event", slog.Any("item", r))
}
