package corpus

// EXPECT: 0
// gin's Query with a harmless literal key.
import (
	"log"

	"github.com/gin-gonic/gin"
)

func page(c *gin.Context) {
	log.Print("page ", c.Query("page"))
}
