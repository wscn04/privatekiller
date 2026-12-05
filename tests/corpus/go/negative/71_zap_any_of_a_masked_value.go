package corpus

// EXPECT: 0
// Third external review: a direct Record implements ObjectMarshaler.

import (
    "go.uber.org/zap"
    "go.uber.org/zap/zapcore"
)

type Record struct { Password string }

func (r Record) MarshalLogObject(enc zapcore.ObjectEncoder) error {
    return nil
}

func audit(logger *zap.Logger, r Record) {
    logger.Info("record", zap.Any("item", r))
}
