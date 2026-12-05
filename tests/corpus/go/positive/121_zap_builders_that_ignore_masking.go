package corpus

// EXPECT: 2
// Second external review: zap.Reflect encodes by reflection, not MarshalLogObject, and zap.Any never
// calls slog's LogValue.
import (
	"log/slog"

	"go.uber.org/zap"
	"go.uber.org/zap/zapcore"
)

type Record struct {
	Password string
}

func (r Record) MarshalLogObject(enc zapcore.ObjectEncoder) error {
	return nil
}

type Masked struct {
	Password string
}

func (m Masked) LogValue() slog.Value {
	return slog.StringValue("redacted")
}

func viaReflect(logger *zap.Logger, r Record) {
	logger.Info("record", zap.Reflect("record", r))
}

func viaWithAny(logger *zap.Logger, m Masked) {
	logger.With(zap.Any("record", m)).Info("record")
}
