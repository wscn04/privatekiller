package corpus

// EXPECT: 1
// go-kit/log: key/value pairs through a levelled logger.
import (
	"github.com/go-kit/log"
	"github.com/go-kit/log/level"
)

func login(logger log.Logger, value string) {
	_ = level.Info(logger).Log("msg", "login", "token", value)
}
