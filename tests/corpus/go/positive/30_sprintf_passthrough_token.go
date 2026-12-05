package corpus

// EXPECT: 1
import (
	"fmt"

	"go.uber.org/zap"
)

func trace(logger *zap.Logger, accessToken string) {
	logger.Info(fmt.Sprintf("token=%s", accessToken))
}
