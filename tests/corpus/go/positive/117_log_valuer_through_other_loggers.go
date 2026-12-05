package corpus

// EXPECT: 2
// LogValue masks a value for slog only: the standard logger formats it with %+v and zap.Any
// encodes it by reflection, so the e-mail address is written out.
import (
	"log"
	"log/slog"

	"go.uber.org/zap"
)

// privatekiller:sensitive
type Account struct {
	ID    string
	Email string
}

func (a Account) LogValue() slog.Value {
	return slog.GroupValue(slog.String("id", a.ID))
}

func audit(logger *zap.Logger, account Account) {
	log.Printf("user %+v", account)
	logger.Info("user", zap.Any("user", account))
}
