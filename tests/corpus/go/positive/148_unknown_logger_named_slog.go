package corpus

// EXPECT: 1
// Sixth external review: a logger of unknown kind named slog; without evidence nothing is exempt.
import "log/slog"
type Record struct { Password string }
func (r Record) LogValue() slog.Value { return slog.StringValue("redacted") }
type Other interface { Info(...any) }
func audit(slog Other, r Record) {
 slog.Info("event", r)
}
