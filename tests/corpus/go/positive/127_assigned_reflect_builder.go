package corpus

// EXPECT: 1
// zap.Reflect assigned before the log call still encodes by reflection, not MarshalLogObject.
import (
	"go.uber.org/zap"
	"go.uber.org/zap/zapcore"
)

type Record struct{ Password string }

func (r Record) MarshalLogObject(enc zapcore.ObjectEncoder) error {
	return nil
}

func audit(logger *zap.Logger, r Record) {
	field := zap.Reflect("record", r)
	logger.Info("record", field)
}
