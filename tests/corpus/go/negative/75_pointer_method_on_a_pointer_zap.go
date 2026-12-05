package corpus

// EXPECT: 0
// Fourth external review.
import (
    "go.uber.org/zap"
    "go.uber.org/zap/zapcore"
)

type Record struct { Password string }

func (r *Record) MarshalLogObject(enc zapcore.ObjectEncoder) error {
    return nil
}

func audit(logger *zap.Logger, r *Record) {
    logger.Info("event", zap.Any("item", r))
}
