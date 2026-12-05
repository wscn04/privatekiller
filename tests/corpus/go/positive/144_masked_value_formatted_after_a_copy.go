package corpus

// EXPECT: 1
// Sixth external review: formatting an interface copy of a masked value builds a string of its fields.
import ("fmt"; "log/slog")
type Record struct { Password string }
func (r Record) LogValue() slog.Value { return slog.StringValue("redacted") }
func audit(r Record) {
 var value any = r
 value = fmt.Sprintf("%+v", value)
 slog.Info("event", slog.Any("item", value))
}
