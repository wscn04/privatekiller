package corpus

// EXPECT: 1
// Third external review: []Record itself does not implement ObjectMarshaler.

import (
    "go.uber.org/zap"
    "go.uber.org/zap/zapcore"
)

type Record struct { Password string }

func (r Record) MarshalLogObject(enc zapcore.ObjectEncoder) error {
    return nil
}

func audit(logger *zap.Logger, records []Record) {
    logger.Info("records", zap.Any("items", records))
}
