package corpus

// EXPECT: 1
// Seventh external review: an inner logger := slog.Default() is another variable; the outer logrus logger formats r.
import ("log/slog"; "github.com/sirupsen/logrus")

type Record struct { Password string }
func (r Record) LogValue() slog.Value { return slog.StringValue("redacted") }

func audit(r Record) {
 logger := logrus.New()
 { logger := slog.Default(); _ = logger }
 logger.Info("event", r)
}
