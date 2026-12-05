package corpus

// EXPECT: 1
// A closure parameter is declared where the local type is visible: it has the local type.
import "log/slog"
type Record struct { Password string }
func (r Record) LogValue() slog.Value { return slog.StringValue("redacted") }
func audit(password string) {
 type Record struct { Password string }
 logRecord := func(r Record) { slog.Info("event", slog.Any("item", r)) }
 logRecord(Record{Password: password})
}
