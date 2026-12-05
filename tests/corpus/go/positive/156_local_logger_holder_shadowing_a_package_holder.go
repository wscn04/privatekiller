package corpus

// EXPECT: 1
// Seventh external review: a local Holder's Logger is logrus, not the package Holder's slog field.
import ("log/slog"; "github.com/sirupsen/logrus")

type Record struct { Password string }
func (r Record) LogValue() slog.Value { return slog.StringValue("redacted") }

type Holder struct { Logger *slog.Logger }

func audit(r Record, logger *logrus.Logger) {
 type Holder struct { Logger *logrus.Logger }
 var h Holder
 h.Logger = logger
 h.Logger.Info("event", r)
}
