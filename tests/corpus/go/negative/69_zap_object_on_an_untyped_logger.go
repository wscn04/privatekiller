package corpus

// EXPECT: 0
// zap.Object encodes through MarshalLogObject whatever the logger's declared type looks like.
import (
	"go.uber.org/zap"
	"go.uber.org/zap/zapcore"
)

type Record struct {
	Password string
}

func (r Record) MarshalLogObject(enc zapcore.ObjectEncoder) error {
	return nil
}

type service struct{ logger interface{ Info(string, ...zap.Field) } }

func (s service) audit(r Record) {
	s.logger.Info("record", zap.Object("record", r))
}
