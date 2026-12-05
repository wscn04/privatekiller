package corpus

// EXPECT: 1
// A named child of a typed logger is a logger too.
import "go.uber.org/zap"

func login(base *zap.Logger, value string) {
	child := base.Named("auth").With(zap.String("component", "login"))
	child.Info("login", zap.String("secret", value))
}
