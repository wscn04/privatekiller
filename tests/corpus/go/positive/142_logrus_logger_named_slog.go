package corpus

// EXPECT: 1
// Fifth external review: a *logrus.Logger named slog formats the value; the name is not evidence.
import ("log/slog"; "github.com/sirupsen/logrus")
type Record struct { Password string }
func (r Record) LogValue() slog.Value { return slog.StringValue("redacted") }
func audit(slog *logrus.Logger, r Record) {
 slog.Info("event", r)
}
