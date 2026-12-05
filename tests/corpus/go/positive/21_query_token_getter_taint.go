package corpus

// EXPECT: 1
import (
	"github.com/gin-gonic/gin"
	"go.uber.org/zap"
)

func callback(c *gin.Context, logger *zap.Logger) {
	v := c.Query("token")
	logger.Info("callback", zap.String("value", v))
}
