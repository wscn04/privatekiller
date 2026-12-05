package corpus

// EXPECT: 1
// Fourth external review.
import (
    "go.uber.org/zap"
    "go.uber.org/zap/zapcore"
)

type Record struct { Password string }

func (r Record) MarshalLogObject(enc zapcore.ObjectEncoder) error {
    return nil
}

func audit(logger *zap.Logger, r Record, password string) {
    logger.Info("event", zap.Any("items", []any{r, password}))
}
