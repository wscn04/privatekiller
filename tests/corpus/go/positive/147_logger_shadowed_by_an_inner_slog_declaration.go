package corpus

// EXPECT: 1
// Sixth external review: a *slog.Logger in an inner block does not change the outer logrus logger.
import ("log/slog"; "github.com/sirupsen/logrus")
type Record struct { Password string }
func (r Record) LogValue() slog.Value { return slog.StringValue("redacted") }
func audit(logger *logrus.Logger, r Record, safe bool) {
 if safe { var logger *slog.Logger; _ = logger }
 logger.Info("event", r)
}
