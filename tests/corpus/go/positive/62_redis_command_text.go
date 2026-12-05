package corpus

// EXPECT: 1
// A go-redis command prints its arguments: `SET key <value>` logs whatever is cached, including
// tokens. Masking one keyword with a regexp does not change that.
import (
	"context"
	"regexp"

	"github.com/redis/go-redis/v9"
	"go.uber.org/zap"
)

var passwordArgument = regexp.MustCompile(`(?i)(\bpassword\b)\s*(\S+)`)

func logCommand(ctx context.Context, logger *zap.Logger, cmd redis.Cmder) {
	logger.Info("redis", zap.String("COMMAND", passwordArgument.ReplaceAllString(cmd.String(), "$1 *****")))
}
