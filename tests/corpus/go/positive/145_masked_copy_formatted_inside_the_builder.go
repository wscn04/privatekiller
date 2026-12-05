package corpus

// EXPECT: 1
// Sixth external review: the same formatting written inside the builder.
import ("fmt"; "log/slog")
type Record struct { Password string }
func (r Record) LogValue() slog.Value { return slog.StringValue("redacted") }
func audit(r Record) {
 var value any = r
 slog.Info("event", slog.Any("item", fmt.Sprintf("%+v", value)))
}
