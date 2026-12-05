package corpus

// EXPECT: 1
// Fifth external review: logrus formats the value and never calls LogValue.
import ("log/slog"; "github.com/sirupsen/logrus")
type Record struct { Password string }
func (r Record) LogValue() slog.Value { return slog.StringValue("redacted") }
func audit(logger *logrus.Logger, r Record) {
 logger.Info("event", r)
}
