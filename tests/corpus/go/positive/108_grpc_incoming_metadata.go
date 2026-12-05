package corpus

// EXPECT: 1
// gRPC: the incoming metadata carries `authorization`.
import (
	"context"
	"log"

	"google.golang.org/grpc/metadata"
)

func intercept(ctx context.Context) {
	md, _ := metadata.FromIncomingContext(ctx)
	log.Print("metadata ", md)
}
