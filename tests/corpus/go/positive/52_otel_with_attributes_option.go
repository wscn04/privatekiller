package corpus

// EXPECT: 1
// trace.WithAttributes passes attributes to StartSpan, AddEvent or RecordError.
import (
	"context"

	"go.opentelemetry.io/otel"
	"go.opentelemetry.io/otel/attribute"
	"go.opentelemetry.io/otel/trace"
)

func start(ctx context.Context, apiKey string) {
	_, span := otel.Tracer("x").Start(ctx, "call", trace.WithAttributes(attribute.String("key", apiKey)))
	defer span.End()
}
