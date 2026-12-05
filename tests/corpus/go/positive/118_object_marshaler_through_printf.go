package corpus

// EXPECT: 1
// MarshalLogObject masks a value for zap's structured fields only; a printf-style call formats it
// with %v and writes every field.
import (
	"go.uber.org/zap"
	"go.uber.org/zap/zapcore"
)

// privatekiller:sensitive
type Account struct {
	ID    string
	Email string
}

func (a Account) MarshalLogObject(enc zapcore.ObjectEncoder) error {
	enc.AddString("id", a.ID)
	return nil
}

func audit(sugar *zap.SugaredLogger, account Account) {
	sugar.Infof("user %v", account)
}
