package corpus

// EXPECT: 1
// Span attributes are exported to the tracing backend next to the logs.
import (
	"go.opentelemetry.io/otel/attribute"
	"go.opentelemetry.io/otel/trace"
)

func annotate(span trace.Span, email string) {
	span.SetAttributes(attribute.String("customer", email))
}
