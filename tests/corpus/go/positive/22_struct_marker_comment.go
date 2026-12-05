package corpus

// EXPECT: 1
import "go.uber.org/zap"

type Profile struct {
	// privatekiller:sensitive national identifier
	Nid string
}

func audit(logger *zap.Logger, p *Profile) {
	logger.Info("profile", zap.Any("profile", p))
}
