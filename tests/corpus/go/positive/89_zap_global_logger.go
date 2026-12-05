package corpus

// EXPECT: 1
// zap's global logger: the call is a method on the result of zap.L(), not a package function.
import "go.uber.org/zap"

func login(value string) {
	zap.L().Info("login", zap.String("password", value))
}
