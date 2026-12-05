package corpus

// EXPECT: 1
// A sugared logger passed as a parameter named z.
import "go.uber.org/zap"

func login(z *zap.SugaredLogger, value string) {
	z.Infow("login", "token", value)
}
