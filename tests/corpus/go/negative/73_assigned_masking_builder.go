package corpus

// EXPECT: 0
// A field builder assigned before the log call still decides the encoding: zap.Object calls
// MarshalLogObject whether it is passed inline or through a variable.
import (
	"go.uber.org/zap"
	"go.uber.org/zap/zapcore"
)

type Record struct{ Password string }

func (r Record) MarshalLogObject(enc zapcore.ObjectEncoder) error {
	return nil
}

func audit(logger *zap.Logger, r Record) {
	field := zap.Object("record", r)
	logger.Info("record", field)
}
