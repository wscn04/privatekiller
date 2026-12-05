package corpus

// EXPECT: 0
// gRPC: one harmless metadata key.
import (
	"context"
	"log"

	"google.golang.org/grpc/metadata"
)

func intercept(ctx context.Context) {
	md, _ := metadata.FromIncomingContext(ctx)
	log.Print("request id ", md.Get("x-request-id"))
}
