package corpus

// EXPECT: 1
// Sixth external review: a *slog.Logger declared after the log call does not change the logrus logger.
import ("log/slog"; "github.com/sirupsen/logrus")
type Record struct { Password string }
func (r Record) LogValue() slog.Value { return slog.StringValue("redacted") }
func audit(logger *logrus.Logger, r Record, safe bool) {
 logger.Info("event", r)
 if safe { var logger *slog.Logger; _ = logger }
}
