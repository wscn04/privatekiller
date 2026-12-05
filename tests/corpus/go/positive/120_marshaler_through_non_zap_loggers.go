package corpus

// EXPECT: 2
// Second external review: MarshalLogObject is called by zap only; a standard-library logger and a
// *slog.Logger named `logger` format the raw value.
import (
	"log"
	"log/slog"

	"go.uber.org/zap/zapcore"
)

type Record struct {
	Password string
}

func (r Record) MarshalLogObject(enc zapcore.ObjectEncoder) error {
	return nil
}

func viaStandardLogger(logger *log.Logger, r Record) {
	logger.Print(r)
}

func viaSlogLogger(logger *slog.Logger, r Record) {
	logger.Info("record", "record", r)
}
