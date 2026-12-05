package corpus

// EXPECT: 1
import "go.uber.org/zap"

func trace(sugar *zap.SugaredLogger, tok string) {
	sugar.Infow("token issued", "token", tok)
}
