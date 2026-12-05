package corpus

// EXPECT: 1
// gin: the whole *http.Request behind the context.
import (
	"log"

	"github.com/gin-gonic/gin"
)

func handler(c *gin.Context) {
	log.Printf("request %+v", c.Request)
}
