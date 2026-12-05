package corpus

// EXPECT: 0
// An identifier attribute is not sensitive.
import (
	"go.opentelemetry.io/otel/attribute"
	"go.opentelemetry.io/otel/trace"
)

func annotate(span trace.Span, merchantID string) {
	span.SetAttributes(attribute.String("merchant_id", merchantID))
}
