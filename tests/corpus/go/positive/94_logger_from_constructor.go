package corpus

// EXPECT: 1
// A logger built in place: the constructor's result is a logger whatever the variable is called.
import "go.uber.org/zap"

func login(value string) {
	lg := zap.NewExample()
	lg.Info("login", zap.String("api_key", value))
}
