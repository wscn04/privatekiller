package corpus

// EXPECT: 1
// Fifth external review: the masked value is assigned on one path only; the other logs the formatted record.
import ("log/slog"; "fmt")
type Record struct { Password string }
func (r Record) LogValue() slog.Value { return slog.StringValue("redacted") }
func audit(r Record, safe bool) {
 var value any = fmt.Sprintf("%+v", r)
 if safe { value = r }
 slog.Info("event", slog.Any("item", value))
}
