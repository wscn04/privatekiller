package corpus

// EXPECT: 1
// A logger held in a struct field with a short name: the field's type makes it a logger.
import "go.uber.org/zap"

type service struct{ l *zap.Logger }

func (s *service) login(value string) {
	s.l.Info("login", zap.String("password", value))
}
