package corpus

// EXPECT: 0
// Only the command's error is logged, not its arguments.
import (
	"github.com/redis/go-redis/v9"
	"go.uber.org/zap"
)

func logFailure(logger *zap.Logger, cmd redis.Cmder) {
	logger.Error("redis failed", zap.Error(cmd.Err()))
}
