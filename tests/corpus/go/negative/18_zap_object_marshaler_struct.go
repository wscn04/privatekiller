package corpus

// EXPECT: 0
// zapcore.ObjectMarshaler is zap's counterpart of slog.LogValuer: the type encodes the fields it
// chooses, so a whole-value zap.Object / zap.Any is not reported.
import (
	"go.uber.org/zap"
	"go.uber.org/zap/zapcore"
)

type Account struct {
	ID    string
	Email string
}

func (a Account) MarshalLogObject(enc zapcore.ObjectEncoder) error {
	enc.AddString("id", a.ID)
	return nil
}

func audit(logger *zap.Logger, a Account) {
	logger.Info("user", zap.Object("user", a))
}
