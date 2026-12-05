package corpus

// EXPECT: 1
// Sixth external review: a variadic MarshalLogObject is not zapcore.ObjectMarshaler; zap.Any reflects.
import ("go.uber.org/zap"; "go.uber.org/zap/zapcore")
type Record struct { Password string }
func (r Record) MarshalLogObject(enc ...zapcore.ObjectEncoder) error { return nil }
func audit(logger *zap.Logger, r Record) {
 logger.Info("event", zap.Any("item", r))
}
