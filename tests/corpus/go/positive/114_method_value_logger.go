package corpus

// EXPECT: 2
// A logger method taken as a value and called later: `info := logger.Info`.
import "go.uber.org/zap"

func login(logger *zap.Logger, sugar *zap.SugaredLogger, password string, token string) {
	info := logger.Info
	info("login", zap.String("password", password))
	debugf := sugar.Debugf
	debugf("token %s", token)
}
